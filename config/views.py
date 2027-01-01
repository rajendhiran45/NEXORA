from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import render, redirect
from django.http import Http404
from config.workspace_pages import workspace_data
from django.views.decorators.http import require_http_methods

from apps.businesses.models import Business, BusinessMember
from apps.branches.models import Branch

User = get_user_model()

def dashboard(request):
    if not request.user.is_authenticated:
        return render(request, 'frontend/welcome.html')
    return render(request, 'frontend/dashboard.html')

@login_required(login_url='login')
def workspace_page(request, page='dashboard'):
    if page == 'branches':
        return redirect('business-settings')
    if page == 'sales':
        return redirect('billing')
    allowed = {
        'inventory': ('Inventory', 'See products, available stock and stock adjustments.', 'inventory'),
        'sales': ('Sales', 'Review transactions and create new sales.', 'sales'),
        'procurement': ('Purchasing', 'Order from suppliers and record deliveries.', 'procurement'),
        'finance': ('Expenses & Finance', 'Record expenses and review business spending.', 'finance'),
        'forecasting': ('Demand Forecasting', 'Estimate future product demand using past sales.', 'forecasting'),
        'assistant': ('Business Assistant', 'Ask questions about your business records.', 'assistant'),
        'activity': ('Activity Log', 'See who created or changed business records.', 'activity'),
        'branches': ('Branches & Team', 'View your business branches and team access.', 'branches'),
    }
    if page not in allowed:
        raise Http404('Workspace page not found')
    from apps.businesses.roles import require_feature
    feature = {'procurement': 'purchasing', 'forecasting': 'forecast',
               'activity': 'activity'}.get(page, page)
    require_feature(request.user, feature)
    title, description, key = allowed[page]
    return render(request, 'frontend/module.html', {
        'page_key': key, 'page_title': title, 'page_description': description,
        **workspace_data(request.user, key, include_requests=request.GET.get('requests') == '1')
    })

@require_http_methods(['GET', 'POST'])
def register(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    from config.business_portal import BusinessForm
    form = BusinessForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        with transaction.atomic():
            business = Business.objects.create(name=d['name'], email=d['email'], city=d['city'])
            user = User.objects.create_user(username=d['username'], email=d['owner_email'], password=d['password'])
            BusinessMember.objects.create(user=user, business=business, role='OWNER')
            branch = Branch.objects.create(business=business, name=d['branch_name'], city=d['city'])
            from apps.audit_logs.services import create_audit_log
            create_audit_log(business, user, 'CREATE', 'Business', business.pk,
                             f'Business {business.name} registered with branch {branch.name}.')
        request.audit_business = business
        login(request, user)
        return redirect('dashboard')
    return render(request, 'frontend/register.html', {'form': form})
