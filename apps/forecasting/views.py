from apps.businesses.roles import RolePermission
from django.shortcuts import render

from datetime import timedelta
from math import ceil

from django.db.models import Sum, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from config.report_dates import filter_sale_dates, local_day

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from apps.businesses.models import BusinessMember
from apps.branches.models import Branch, BranchAssignment
from apps.inventory.models import Product, Inventory
from apps.sales.models import SaleItem


def accessible_branches(user):
    from apps.businesses.access import accessible_branches
    return accessible_branches(user)


class DemandForecastView(APIView):
    permission_classes = [IsAuthenticated, RolePermission]

    def post(self, request):

        # 1. Validate input
        try:
            branch_id = int(request.data.get('branch_id'))
            product_id = int(request.data.get('product_id'))
            horizon = int(request.data.get('horizon', 7))
        except (TypeError, ValueError):
            raise ValidationError({
                'detail': 'Provide valid branch_id and product_id.'
            })

        if not 1 <= horizon <= 30:
            raise ValidationError({
                'horizon': 'Choose between 1 and 30 forecast days.'
            })

        branch = get_object_or_404(
            accessible_branches(request.user),
            id=branch_id
        )

        product = get_object_or_404(
            Product,
            id=product_id,
            business_id=branch.business_id,
            is_active=True
        )

        # 2. Collect historical sales
        today = timezone.localdate()
        window_start = today - timedelta(days=179)

        items = filter_sale_dates(
            SaleItem.objects.filter(sale__branch=branch, product=product),
            window_start, today, field='sale__created_at'
        ).order_by().values_list('sale__created_at', 'quantity')
        sales_by_date = {}
        for created_at, quantity in items.iterator(chunk_size=2000):
            day = local_day(created_at)
            sales_by_date[day] = sales_by_date.get(day, 0) + quantity

        if not sales_by_date:
            raise ValidationError({
                'detail': 'No historical sales found for this product.'
            })

        first_sale_date = min(sales_by_date)
        history_start = max(window_start, first_sale_date)

        history_dates = []
        history_values = []

        current_date = history_start

        while current_date <= today:
            history_dates.append(current_date)
            history_values.append(
                float(sales_by_date.get(current_date, 0))
            )
            current_date += timedelta(days=1)

        if len(history_values) < 45:
            raise ValidationError({
                'detail': (
                    'At least 45 days of sales history are required '
                    'for this initial forecasting model.'
                ),
                'available_days': len(history_values)
            })

        # 3. Build machine learning features
        X = []
        y = []

        for i in range(7, len(history_values)):
            features = [
                history_values[i - 1],       # Previous day sales
                history_values[i - 7],       # Sales seven days ago
                sum(history_values[i - 7:i]) / 7,  # 7-day average
                history_dates[i].weekday(),
                history_dates[i].month
            ]

            X.append(features)
            y.append(history_values[i])

        if len(X) < 30:
            raise ValidationError({
                'detail': 'Not enough training records for this model.'
            })

        # 4. Train and evaluate the model
        from sklearn.ensemble import RandomForestRegressor
        from sklearn.metrics import mean_absolute_error

        split_index = int(len(X) * 0.8)

        X_train = X[:split_index]
        y_train = y[:split_index]

        X_test = X[split_index:]
        y_test = y[split_index:]

        model = RandomForestRegressor(
            n_estimators=200,
            random_state=42,
            min_samples_leaf=2,
            n_jobs=1
        )

        model.fit(X_train, y_train)

        test_predictions = model.predict(X_test)
        mae = mean_absolute_error(y_test, test_predictions)

        # Retrain using all available records
        model.fit(X, y)

        # 5. Forecast future demand recursively
        forecast_history = history_values.copy()
        forecasts = []

        for day in range(1, horizon + 1):
            forecast_date = today + timedelta(days=day)

            features = [[
                forecast_history[-1],
                forecast_history[-7],
                sum(forecast_history[-7:]) / 7,
                forecast_date.weekday(),
                forecast_date.month
            ]]

            prediction = max(
                0.0,
                float(model.predict(features)[0])
            )

            forecasts.append({
                'date': forecast_date.isoformat(),
                'predicted_quantity': round(prediction, 2)
            })

            forecast_history.append(prediction)

        total_demand = sum(
            item['predicted_quantity'] for item in forecasts
        )

        # 6. Calculate restocking recommendation
        inventory = Inventory.objects.filter(
            branch=branch,
            product=product
        ).first()

        current_stock = inventory.quantity if inventory else None
        reorder_level = inventory.reorder_level if inventory else None

        if inventory:
            recommended_restock = max(
                0,
                ceil(total_demand + reorder_level - current_stock)
            )
        else:
            recommended_restock = None

        # 7. Return results
        return Response({
            'branch': branch.name,
            'product': product.name,
            'forecast_horizon_days': horizon,
            'training_days': len(history_values),
            'model': 'RandomForestRegressor',
            'evaluation': {
                'mean_absolute_error': round(
                    float(mae), 2
                ),
                'test_records': len(X_test)
            },
            'forecast': forecasts,
            'total_predicted_demand': round(total_demand, 2),
            'inventory': {
                'current_stock': current_stock,
                'reorder_level': reorder_level,
                'recommended_restock_quantity': recommended_restock
            },
            'note': (
                'This is an experimental demand estimate based on '
                'historical sales. Restocking recommendations are '
                'suggestions, not automatic purchase orders.'
            )
        })
