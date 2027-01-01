from decimal import Decimal
from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Prefetch
from django.db.models import Q
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods
from apps.businesses.models import Business, BusinessMember
from apps.businesses.access import accessible_businesses, accessible_branches
from apps.branches.models import Branch, BranchAssignment
from apps.branches.services import assign_manager, assign_employee
from apps.inventory.models import Product
from apps.sales.models import Sale
from apps.sales.serializers import SaleCreateSerializer
from apps.audit_logs.services import create_audit_log

User = get_user_model()


class BusinessForm(forms.Form):
    name = forms.CharField(max_length=150, label='Business name')
    email = forms.EmailField(label='Business email')
    city = forms.CharField(max_length=100)
    branch_name = forms.CharField(max_length=150, initial='Main Branch', label='First branch name')
    username = forms.CharField(max_length=150, label='Owner username', validators=[UnicodeUsernameValidator()])
    owner_email = forms.EmailField(label='Owner email')
    password = forms.CharField(widget=forms.PasswordInput, label='Owner password')

    def clean_email(self):
        email = self.cleaned_data['email']
        if Business.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('This business email is already in use.')
        return email

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError('This username is already in use.')
        return username

    def clean(self):
        data = super().clean()
        if data.get('password'):
            try:
                password_validation.validate_password(data['password'], User(username=data.get('username', '')))
            except ValidationError as exc:
                self.add_error('password', exc)
        return data


@login_required
@require_http_methods(['GET'])
def developer_businesses(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    return render(request, 'frontend/business_portal.html', {
        'mode': 'developer', 'page_title': 'Business directory',
        'businesses': Business.objects.order_by('name'),
    })


class BusinessDetailsForm(forms.ModelForm):
    class Meta:
        model = Business
        fields = ['name', 'email', 'city', 'phone', 'address', 'tax_rate',
                  'loyalty_earn_step', 'loyalty_point_value']
        labels = {'tax_rate': 'Tax rate (%)', 'loyalty_earn_step': 'Rupees spent per point',
                  'loyalty_point_value': 'Rupee value per redeemed point'}

    def clean(self):
        data = super().clean()
        if data.get('tax_rate') is not None and not 0 <= data['tax_rate'] <= 100:
            self.add_error('tax_rate', 'Enter a percentage from 0 to 100.')
        for field in ('loyalty_earn_step', 'loyalty_point_value'):
            if data.get(field) is not None and data[field] <= 0:
                self.add_error(field, 'Enter a value greater than zero.')
        return data


class ResetPasswordForm(forms.Form):
    member = forms.ModelChoiceField(queryset=BusinessMember.objects.none(), label='Team account')
    password = forms.CharField(widget=forms.PasswordInput, label='New password')

    def __init__(self, *args, members, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['member'].queryset = members

    def clean(self):
        data = super().clean()
        if data.get('password') and data.get('member'):
            try:
                password_validation.validate_password(data['password'], data['member'].user)
            except ValidationError as exc:
                self.add_error('password', exc)
        return data


class BranchForm(forms.Form):
    name = forms.CharField(max_length=150, label='Branch name')
    city = forms.CharField(max_length=100)
    address = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 2}))


class TeamForm(forms.Form):
    first_name = forms.CharField(max_length=150, required=False, label='First name')
    last_name = forms.CharField(max_length=150, required=False, label='Last name')
    username = forms.CharField(max_length=150, validators=[UnicodeUsernameValidator()])
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput, label='Temporary password')
    branch = forms.ModelChoiceField(queryset=Branch.objects.none(), label='Assigned branch')
    role = forms.ChoiceField(choices=[('EMPLOYEE', 'Employee'), ('MANAGER', 'Branch manager')])

    def __init__(self, *args, branches, can_manage_roles=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['branch'].queryset = branches
        if not can_manage_roles:
            del self.fields['role']

    def clean_username(self):
        value = self.cleaned_data['username']
        if User.objects.filter(username__iexact=value).exists():
            raise forms.ValidationError('This username is already in use.')
        return value

    def clean(self):
        data = super().clean()
        if data.get('password'):
            try:
                password_validation.validate_password(data['password'], User(username=data.get('username', '')))
            except ValidationError as exc:
                self.add_error('password', exc)
        return data


class TeamMemberChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, member):
        return f'{member.display_label} ({member.get_role_display()})'


class AssignmentForm(forms.Form):
    member = TeamMemberChoiceField(queryset=BusinessMember.objects.none(), label='Team member')
    branch = forms.ModelChoiceField(queryset=Branch.objects.none(), label='Branch')

    def __init__(self, *args, members, branches, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['member'].queryset = members
        self.fields['branch'].queryset = branches


@login_required
@require_http_methods(['GET', 'POST'])
def business_settings(request, business_id=None):
    if business_id:
        business = get_object_or_404(accessible_businesses(request.user), pk=business_id)
    else:
        choices = accessible_businesses(request.user)
        if choices.count() != 1:
            return render(request, 'frontend/business_portal.html', {
                'mode': 'choose', 'page_title': 'Business settings', 'businesses': choices})
        business = choices.first()
    membership = BusinessMember.objects.filter(user=request.user, business=business, is_active=True).first()
    owner = request.user.is_superuser or bool(membership and membership.role == 'OWNER')
    manager = bool(membership and membership.role == 'MANAGER')
    if not owner and not manager:
        raise PermissionDenied
    branches = business.branches.filter(is_active=True)
    if not owner:
        branches = accessible_branches(request.user).filter(business=business, is_active=True)
    branches = branches.select_related('manager__user').prefetch_related(Prefetch(
        'assignments', queryset=BranchAssignment.objects.filter(
            member__role='EMPLOYEE', member__is_active=True
        ).select_related('member__user').order_by('member__user__username'),
        to_attr='visible_employees'
    ))
    action = request.POST.get('action') if request.method == 'POST' else None
    branch_form = BranchForm(request.POST if action == 'branch' else None)
    team_form = TeamForm(request.POST if action == 'team' else None, branches=branches, can_manage_roles=owner)
    employee_roles = ['EMPLOYEE', 'MANAGER'] if owner else ['EMPLOYEE']
    employee_members = business.members.filter(is_active=True, role__in=employee_roles).select_related('user')
    if not owner:
        employee_members = employee_members.filter(
            Q(branch_assignments__branch__in=branches) | Q(branch_assignments__isnull=True)
        ).distinct()
    employee_form = AssignmentForm(request.POST if action == 'assign' else None,
        members=employee_members, branches=branches)
    manager_form = AssignmentForm(request.POST if action in ('manager', 'replace_manager') else None,
        members=business.members.filter(is_active=True, role__in=['EMPLOYEE', 'MANAGER']), branches=branches)
    can_edit_details = bool(membership and membership.role == 'OWNER' and not request.user.is_superuser)
    details_form = BusinessDetailsForm(request.POST if action == 'details' else None, instance=business)
    reset_form = ResetPasswordForm(request.POST if action == 'password' else None,
        members=business.members.filter(is_active=True, role__in=['MANAGER', 'EMPLOYEE'],
            user__is_staff=False, user__is_superuser=False).exclude(
                user_id__in=BusinessMember.objects.exclude(business=business).values('user_id')
            ).select_related('user'))
    if action in ('details', 'password') and not can_edit_details:
        raise PermissionDenied
    if action == 'details' and details_form.is_valid():
        details_form.save()
        create_audit_log(business, request.user, 'UPDATE', 'Business', business.pk, 'Business details updated.')
        messages.success(request, 'Business details saved.')
        return redirect('business-settings-id', business_id=business.pk)
    if action == 'password' and reset_form.is_valid():
        member = reset_form.cleaned_data['member']
        member.user.set_password(reset_form.cleaned_data['password'])
        member.user.save(update_fields=['password'])
        create_audit_log(business, request.user, 'UPDATE', 'Account', member.user_id, 'Team password reset.')
        messages.success(request, 'Team password reset.')
        return redirect('business-settings-id', business_id=business.pk)
    if action in ('branch', 'manager', 'replace_manager') and not owner:
        raise PermissionDenied
    if action == 'branch' and branch_form.is_valid():
        if Branch.objects.filter(business=business, name__iexact=branch_form.cleaned_data['name']).exists():
            branch_form.add_error('name', 'A branch with this name already exists.')
        else:
            branch = Branch.objects.create(business=business, **branch_form.cleaned_data)
            create_audit_log(business, request.user, 'CREATE', 'Branch', branch.pk, f'Branch {branch.name} created.')
            messages.success(request, 'Branch added.')
            return redirect('business-settings-id', business_id=business.pk)
    if action == 'team' and team_form.is_valid():
        d = team_form.cleaned_data
        try:
            with transaction.atomic():
                user = User.objects.create_user(username=d['username'], email=d['email'], password=d['password'], first_name=d.get('first_name', ''), last_name=d.get('last_name', ''))
                member = BusinessMember.objects.create(user=user, business=business, role=d.get('role', 'EMPLOYEE'))
                if member.role == 'MANAGER':
                    assign_manager(d['branch'].pk, member.pk)
                else:
                    assign_employee(d['branch'].pk, member.pk)
        except ValidationError as exc:
            team_form.add_error('branch', exc)
        else:
            create_audit_log(business, request.user, 'CREATE', 'Account', user.pk,
                             f'{member.get_role_display()} account {user.username} created and assigned to {d["branch"].name}.')
            messages.success(request, 'Team account created.')
            return redirect('business-settings-id', business_id=business.pk)
    if action in ('assign', 'manager', 'replace_manager'):
        form = employee_form if action == 'assign' else manager_form
        if form.is_valid():
            member, branch = form.cleaned_data['member'], form.cleaned_data['branch']
            try:
                if action == 'assign':
                    assign_employee(branch.pk, member.pk, demote_manager=owner)
                else:
                    assign_manager(branch.pk, member.pk, replace=action == 'replace_manager')
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                create_audit_log(business, request.user, 'UPDATE', 'BranchAssignment', branch.pk,
                                 f'{member.user.username} assigned to {branch.name} as {member.get_role_display()}.')
                messages.success(request, 'Branch assignment saved.')
                return redirect('business-settings-id', business_id=business.pk)
    return render(request, 'frontend/business_portal.html', {
        'mode': 'settings', 'page_title': 'Business & Team', 'business': business,
        'branches': branches, 'can_manage_branches': owner, 'can_edit_details': can_edit_details,
        'details_form': details_form, 'reset_form': reset_form,
        'branch_form': branch_form, 'team_form': team_form, 'employee_form': employee_form, 'manager_form': manager_form,
    })


@login_required
@require_http_methods(['GET', 'POST'])
def billing(request):
    from apps.branches.services import employee_billing_branch
    from apps.sales.models import Customer
    branch = employee_billing_branch(request.user)
    if not branch:
        raise PermissionDenied('Billing is available to employees with an assigned branch.')
    request.audit_business = branch.business
    products = Product.objects.filter(stock_records__branch=branch, is_active=True).distinct().order_by('name')
    errors = []
    if request.method == 'POST':
        ids = request.POST.getlist('product')
        quantities = request.POST.getlist('quantity')
        payload = {
            'customer': request.POST.get('customer') or None,
            'discount_percent': request.POST.get('discount_percent') or '0',
            'points_redeemed': request.POST.get('points_redeemed') or '0',
            'items': [{'product': p, 'quantity': q} for p, q in zip(ids, quantities)],
        }
        if request.POST.get('branch'):
            payload['branch'] = request.POST['branch']
        serializer = SaleCreateSerializer(data=payload, context={'request': request})
        try:
            serializer.is_valid(raise_exception=True)
            sale = serializer.save()
        except Exception as exc:
            from rest_framework.exceptions import ValidationError as APIValidationError
            if isinstance(exc, APIValidationError):
                from apps.common_errors import readable_errors
                errors = readable_errors(exc.detail)
            else:
                raise
        else:
            messages.success(request, 'Invoice created and inventory updated.')
            return redirect('bill-detail', sale_id=sale.pk)
    return render(request, 'frontend/billing.html', {
        'page_title': 'Billing', 'page_key': 'billing', 'branch': branch, 'products': products,
        'customers': Customer.objects.filter(business=branch.business).order_by('name'),
        'sales': Sale.objects.filter(branch=branch).select_related('customer').order_by('-pk')[:100],
        'errors': errors, 'posted': request.POST,
        'bill_rows': list(zip(request.POST.getlist('product'), request.POST.getlist('quantity'))) or [('', '1')],
        'selected_customer': request.POST.get('customer') if request.method == 'POST' else request.GET.get('customer'),
    })


@login_required
@require_http_methods(['POST'])
def add_billing_customer(request):
    from apps.branches.services import employee_billing_branch
    from apps.sales.forms import CustomerForm
    from apps.sales.models import Customer
    from apps.audit_logs.services import create_audit_log
    branch = employee_billing_branch(request.user)
    if not branch:
        raise PermissionDenied
    request.audit_business = branch.business
    form = CustomerForm(request.POST)
    if form.is_valid():
        with transaction.atomic():
            Business.objects.select_for_update().get(pk=branch.business_id)
            phone = form.cleaned_data['phone']
            if Customer.objects.filter(business=branch.business, phone=phone).exists():
                form.add_error('phone', 'A customer with this phone number already exists.')
            else:
                customer = Customer.objects.create(business=branch.business, **form.cleaned_data)
                create_audit_log(branch.business, request.user, 'CREATE', 'Customer', customer.pk, 'Customer created.')
                return redirect(f'/workspace/billing/?customer={customer.pk}')
    messages.error(request, 'Customer could not be added. Check the name and phone number.')
    return redirect('billing')


@login_required
def my_branch(request):
    from apps.branches.services import employee_billing_branch
    branch = employee_billing_branch(request.user)
    if not branch:
        raise PermissionDenied
    return render(request, 'frontend/my_branch.html', {'branch': branch, 'page_title': 'My branch'})


@login_required
def bill_detail(request, sale_id):
    from apps.businesses.roles import require_feature
    require_feature(request.user, 'billing')
    sale = get_object_or_404(Sale.objects.select_related('branch__business', 'customer', 'created_by')
                             .prefetch_related('items__product'), pk=sale_id,
                             branch__in=accessible_branches(request.user))
    return render(request, 'frontend/bill_detail.html', {'sale': sale, 'page_title': f'Bill #{sale.pk}', 'page_key': 'billing'})


@login_required
def bill_print(request, sale_id):
    from apps.businesses.roles import require_feature
    require_feature(request.user, 'billing')
    sale = get_object_or_404(Sale.objects.select_related('branch__business', 'customer')
                             .prefetch_related('items__product'), pk=sale_id,
                             branch__in=accessible_branches(request.user))
    return render(request, 'frontend/bill_print.html', {'sale': sale})
