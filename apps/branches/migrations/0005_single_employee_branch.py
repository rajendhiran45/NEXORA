from django.db import migrations


def keep_first(apps, schema_editor):
    Assignment = apps.get_model('branches', 'BranchAssignment')
    db = schema_editor.connection.alias
    seen = set()
    for row in Assignment.objects.using(db).filter(member__role='EMPLOYEE').order_by('assigned_at', 'pk').iterator():
        if row.member_id in seen:
            Assignment.objects.using(db).filter(pk=row.pk).delete()
        else:
            seen.add(row.member_id)


class Migration(migrations.Migration):
    dependencies = [('branches', '0004_backfill_branch_manager')]
    operations = [migrations.RunPython(keep_first, migrations.RunPython.noop)]
