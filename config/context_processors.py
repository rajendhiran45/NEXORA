from apps.businesses.access import primary_membership
from apps.businesses.roles import ROLE_FEATURES


def workspace_identity(request):
    user = request.user
    if not user.is_authenticated:
        return {'workspace_features': set()}
    memberships = primary_membership(user).select_related('business')
    first = memberships.first()
    features = set.union(set(), *ROLE_FEATURES.values()) if user.is_superuser else ROLE_FEATURES.get(first.role if first else '', set())
    if user.is_superuser:
        features = features - {'billing'}
    return {
        'workspace_features': features,
        'is_developer': user.is_superuser,
        'can_manage_business': user.is_superuser or bool(first and first.role in ('OWNER', 'MANAGER')),
        'workspace_name': 'Developer console' if user.is_superuser else (first.business.name if first else 'Workspace'),
        'workspace_role': 'Developer' if user.is_superuser else (first.get_role_display() if first else 'Member'),
    }
