from django.db import migrations


def backfill(apps, schema_editor):
    Branch = apps.get_model('branches', 'Branch')
    Assignment = apps.get_model('branches', 'BranchAssignment')
    db = schema_editor.connection.alias
    # Retain the earliest valid manager for each branch.
    for branch in Branch.objects.using(db).all().iterator():
        assignments = Assignment.objects.using(db).filter(
            branch_id=branch.pk, member__role='MANAGER', member__is_active=True,
            member__business_id=branch.business_id
        ).order_by('assigned_at', 'pk')
        first = assignments.first()
        if first:
            Branch.objects.using(db).filter(pk=branch.pk).update(manager_id=first.member_id)
            assignments.exclude(pk=first.pk).delete()
        Assignment.objects.using(db).filter(branch_id=branch.pk, member__role='MANAGER').exclude(
            member_id=first.member_id if first else None
        ).delete()


class Migration(migrations.Migration):
    dependencies = [('branches', '0003_branch_manager')]
    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
