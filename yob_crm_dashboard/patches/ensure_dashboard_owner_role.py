from yob_crm_dashboard.dashboard_visibility import ensure_owner_role


def execute():
    # Insights imports shipped workbooks in its after_migrate hook.
    ensure_owner_role()
