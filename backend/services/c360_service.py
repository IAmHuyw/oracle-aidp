"""Wires the C360 domain modules together.

`DataService` keeps the interface that routers and agents already call. It holds no logic:
new code belongs in `app/modules/*`, and new callers should use the module attributes
(`data_svc.leads.create_lead(...)`) instead of the names listed below.
"""

from __future__ import annotations

from app.modules.analytics.ai_performance import AiPerformanceService
from app.modules.analytics.dashboard import DashboardService
from app.modules.assistant.customer_tools import CustomerTools
from app.modules.audit.service import AuditService
from app.modules.care.service import CareService
from app.modules.customers.aidp import AidpSource
from app.modules.customers.event_reeval import EventReevaluationService
from app.modules.customers.gold import GoldRepository
from app.modules.customers.service import CustomerService
from app.modules.identity.grants import GrantService
from app.modules.sales.alerts import AlertFeedbackService
from app.modules.sales.leads import LeadService
from app.modules.sales.portfolio import PortfolioService
from services.migrations import run_operational_migrations


class DataService:
    def __init__(self) -> None:
        run_operational_migrations()
        self.grants = GrantService()
        self.audit = AuditService(self.grants)
        self.aidp = AidpSource()
        self.gold = GoldRepository(self.aidp)
        self.events = EventReevaluationService(self.gold)
        self.customers = CustomerService(self.grants, self.audit, self.aidp, self.gold, self.events)
        self.care = CareService(self.grants, self.audit, self.customers, self.events)
        self.leads = LeadService(self.grants, self.audit, self.customers, self.care, self.events)
        self.portfolio = PortfolioService(self.grants, self.audit, self.gold, self.leads)
        self.alerts = AlertFeedbackService(self.grants, self.audit, self.gold, self.customers, self.events)
        self.dashboard = DashboardService(self.grants, self.audit, self.aidp, self.gold, self.customers)
        self.ai_performance = AiPerformanceService(self.grants, self.audit, self.gold)
        self.tools = CustomerTools(self.grants, self.gold, self.customers, self.care)

        self.get_grants = self.grants.get_grants
        self.get_grant = self.grants.get_grant

        self.log_audit = self.audit.log_audit
        self.log_ai_event = self.audit.log_ai_event
        self.record_ai_feedback = self.audit.record_ai_feedback
        self.list_audit_logs = self.audit.list_audit_logs
        self.list_audit_logs_paginated = self.audit.list_audit_logs_paginated

        self.get_system_status = self.aidp.get_system_status
        self.reload_aidp = self.aidp.reload_aidp
        self.save_share_profile = self.aidp.save_share_profile

        self.list_customers = self.customers.list_customers
        self.get_customer_detail = self.customers.get_customer_detail
        self.get_consent = self.customers.get_consent
        self.update_consent = self.customers.update_consent
        self.list_visible_customer_index = self.customers.list_visible_customer_index
        self.bulk_note = self.customers.bulk_note
        self.bulk_assign_rm = self.customers.bulk_assign_rm
        self.export_customers_csv = self.customers.export_customers_csv

        self.tool_check_live_compliance = self.care.check_live_compliance
        self.save_smart_note = self.care.save_smart_note
        self.list_smart_notes = self.care.list_smart_notes
        self.close_incident = self.care.close_incident
        self.resolve_retained = self.care.resolve_retained
        self.record_followup = self.care.record_followup
        self.create_care_plan = self.care.create_care_plan

        self.list_leads = self.leads.list_leads
        self.check_lead_eligibility = self.leads.check_lead_eligibility
        self.create_lead = self.leads.create_lead
        self.update_lead_status = self.leads.update_lead_status
        self.get_lead_events = self.leads.get_lead_events
        self.set_lead_callback = self.leads.set_lead_callback
        self.delete_lead = self.leads.delete_lead
        self.export_leads_csv = self.leads.export_leads_csv

        self.get_rm_portfolio = self.portfolio.get_rm_portfolio
        self.update_work_queue_status = self.portfolio.update_work_queue_status
        self.export_rm_portfolio_csv = self.portfolio.export_rm_portfolio_csv

        self.save_recommendation_feedback = self.alerts.save_recommendation_feedback
        self.list_recommendation_feedback = self.alerts.list_recommendation_feedback
        self.list_rm_alerts = self.alerts.list_rm_alerts
        self.update_rm_alert_status = self.alerts.update_rm_alert_status
        self.simulate_rm_alert = self.alerts.simulate_rm_alert

        self.get_dashboard = self.dashboard.get_dashboard
        self.export_dashboard_csv = self.dashboard.export_dashboard_csv
        self.get_ai_performance = self.ai_performance.get_ai_performance
        self.get_ai_performance_proposals = self.ai_performance.get_ai_performance_proposals
        self.export_ai_performance_csv = self.ai_performance.export_ai_performance_csv

        self.tool_get_customer_profile = self.tools.tool_get_customer_profile
        self.tool_get_holdings_and_cards = self.tools.tool_get_holdings_and_cards
        self.tool_get_interaction_history = self.tools.tool_get_interaction_history
        self.tool_get_nbo_nba = self.tools.tool_get_nbo_nba
        self.tool_query_portfolio = self.tools.tool_query_portfolio
