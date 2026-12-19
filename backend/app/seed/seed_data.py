"""Idempotent demo data seeder for DealMind AI (6 customers, 8 deals, 32 interactions, 5 demo users)."""
from __future__ import annotations

import argparse
from datetime import date
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.local_provider import LocalChatModel, LocalEmbeddingModel
from app.core.config import settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.models import (
    AuditLog,
    Contact,
    Customer,
    Deal,
    FollowUpTask,
    Notification,
    ObjectionStrategy,
    User,
)
import app.db.session as db_session
from app.services.audit_service import create_notification, log_audit
from app.services.intelligence_service import refresh_deal_risk_alerts
from app.services.memory_service import ingest_interaction

DEMO_USERS = [
    ("admin@dealmind.demo", "Avery Chen", "DemoAdmin!2026", "admin", None),
    ("manager@dealmind.demo", "Jordan Patel", "DemoManager!2026", "manager", None),
    ("rep1@dealmind.demo", "Maya Brooks", "DemoRep1!2026", "sales_rep", "manager@dealmind.demo"),
    ("rep2@dealmind.demo", "Liam Carter", "DemoRep2!2026", "sales_rep", "manager@dealmind.demo"),
    ("viewer@dealmind.demo", "Samira Nair", "DemoViewer!2026", "viewer", None),
]

STRATEGIES_CATALOG = [
    ("long-term value", "pricing", "Quantify multi-year ROI, operational savings, and total cost of ownership.", "Explain long-term business value and ROI"),
    ("phased pricing", "pricing", "Structure deployment into phased milestones to fit annual budget ceilings.", "Propose phased pricing or milestone-based rollout"),
    ("discount", "pricing", "Offer direct price reduction (small sample historically correlated with lower win rates).", "Evaluate discount impact carefully before offering"),
    ("competitor comparison", "competitor", "Provide transparent side-by-side capability and TCO benchmark.", "Compare capabilities fairly against the evaluated alternative"),
    ("security documentation", "security", "Share SOC 2 Type II, ISO 27001, encryption, and data residency evidence.", "Prepare verified security documentation"),
    ("involve decision-maker", "approval", "Align executive sponsor / CFO / Sales Director early with a business case.", "Arrange a meeting with the decision-maker"),
]


def seed_database(db: Session, reset: bool = False) -> dict[str, int]:
    """Seed fictional demonstration data idempotently. Safe to run multiple times."""
    if reset:
        Base.metadata.drop_all(bind=db_session.engine)
        Base.metadata.create_all(bind=db_session.engine)

    # 1. Seed users idempotently
    email_to_user: dict[str, User] = {}
    for email, name, pwd, role, mgr_email in DEMO_USERS:
        existing = db.scalar(select(User).where(User.email == email))
        if not existing:
            mgr_id = email_to_user[mgr_email].id if mgr_email and mgr_email in email_to_user else None
            existing = User(
                email=email,
                name=name,
                password_hash=hash_password(pwd),
                role=role,
                manager_id=mgr_id,
                is_active=True,
                is_demo=True,
            )
            db.add(existing)
            db.flush()
        email_to_user[email] = existing

    # 2. Seed ObjectionStrategy catalog
    for name, cat, desc, rec in STRATEGIES_CATALOG:
        if not db.scalar(select(ObjectionStrategy).where(ObjectionStrategy.name == name)):
            db.add(ObjectionStrategy(name=name, category=cat, description=desc, recommended_action=rec))

    db.flush()

    # Check if demo customers already exist
    if db.scalar(select(Customer).limit(1)) is not None:
        db.commit()
        return {"seeded": 0, "skipped_existing": 1}

    rep1 = email_to_user["rep1@dealmind.demo"]
    rep2 = email_to_user["rep2@dealmind.demo"]
    admin = email_to_user["admin@dealmind.demo"]

    chat_model = LocalChatModel()
    embed_model = LocalEmbeddingModel(dim=settings.EMBEDDING_DIM)

    def create_customer(name, industry, size_band, owner, contacts):
        c = Customer(
            name=name,
            industry=industry,
            size_band=size_band,
            website=f"https://{name.lower().replace(' ', '')}.example.com",
            notes="Fictional demonstration account.",
            is_demo=True,
            owner_id=owner.id,
        )
        db.add(c)
        db.flush()
        for cname, cemail, crole in contacts:
            db.add(Contact(customer_id=c.id, name=cname, email=cemail, role=crole))
        db.flush()
        return c

    c_abc = create_customer(
        "ABC Technologies",
        "Enterprise Software",
        "1000-5000",
        rep1,
        [("Elena Vance", "elena@abctech.example.com", "IT Manager"), ("Marcus Reid", "marcus@abctech.example.com", "Sales Director")],
    )
    c_globex = create_customer(
        "Globex Corp",
        "Industrial Manufacturing",
        "500-1000",
        rep1,
        [("Hannah Kim", "hannah@globex.example.com", "VP Sales"), ("David Ortiz", "david@globex.example.com", "CFO")],
    )
    c_hooli = create_customer(
        "Hooli Inc",
        "Cloud Infrastructure",
        "1000-5000",
        rep1,
        [("Priya Shah", "priya@hooli.example.com", "CISO"), ("Noah Bell", "noah@hooli.example.com", "CTO")],
    )
    c_initech = create_customer(
        "Initech Systems",
        "Financial Services",
        "250-500",
        rep1,
        [("Peter Gibbons", "peter@initech.example.com", "Procurement Manager")],
    )
    c_umbrella = create_customer(
        "Umbrella Bio",
        "Healthcare & Biotech",
        "500-1000",
        rep2,
        [("Claire Foster", "claire@umbrella.example.com", "Security Officer")],
    )
    c_stark = create_customer(
        "Stark Logistics",
        "Supply Chain",
        "1000-5000",
        rep1,
        [("Victor Stone", "victor@stark.example.com", "CTO"), ("Grace Park", "grace@stark.example.com", "IT Manager")],
    )

    def create_deal(customer, name, value, status, stage, owner, reason, interactions):
        d = Deal(
            customer_id=customer.id,
            name=name,
            value=value,
            currency="USD",
            stage=stage,
            expected_close_date=date(2026, 12, 15),
            probability_estimate=0.95 if status == "won" else (0.05 if status == "lost" else 0.55),
            owner_id=owner.id,
            status=status,
            outcome_reason=reason,
            is_demo=True,
        )
        db.add(d)
        db.flush()
        for dt_str, src_type, src_name, raw_text in interactions:
            ingest_interaction(
                db,
                deal=d,
                interaction_date=date.fromisoformat(dt_str),
                source_type=src_type,
                source_name=src_name,
                raw_text=raw_text,
                user=owner,
                chat_model=chat_model,
                embed_model=embed_model,
            )
        return d

    # Deal 1: Flagship ABC Technologies (exact dates & facts preserved!)
    d_abc = create_deal(
        c_abc,
        "Enterprise Software Deal",
        500000,
        "active",
        "negotiation",
        rep1,
        None,
        [
            ("2026-09-01", "transcript", "meeting_1.txt", "Customer: Your product is too expensive and exceeds our budget."),
            ("2026-09-15", "transcript", "meeting_2.txt", "Customer: We are comparing with ABC Software, which looks like an alternative."),
            ("2026-10-02", "transcript", "meeting_3.txt", "Customer: Our IT Manager has data security concerns."),
            ("2026-10-20", "transcript", "meeting_4.txt", "Customer: Please give a discount; Sales Director approval is pending."),
        ],
    )

    # Deal 2: Globex Platform (won, long-term value)
    create_deal(
        c_globex,
        "Globex Platform",
        300000,
        "won",
        "closed_won",
        rep1,
        "Won on quantified 3-year ROI and executive alignment.",
        [
            ("2026-02-14", "transcript", "globex_discovery.txt", "Customer: We need a CRM intelligence layer integrated with SSO and audit logs.\nRep: I will send the integration checklist by 2026-02-18."),
            ("2026-03-01", "transcript", "globex_pricing.txt", "Customer: This is too expensive for our budget of $300k.\nRep: Let me explain the long-term value and ROI over three years."),
            ("2026-03-08", "email", "globex_cfo_email.txt", "Customer: Our CFO reviewed the payback model and agreed to proceed with annual billing."),
            ("2026-03-14", "crm_note", "globex_close_note.txt", "Customer: Final sign-off granted by CFO and VP Sales; contract approved."),
        ],
    )

    # Deal 3: Hooli Suite (won, long-term value + security documentation)
    create_deal(
        c_hooli,
        "Hooli Suite",
        450000,
        "won",
        "closed_won",
        rep1,
        "Won after SOC 2 documentation and ROI modeling.",
        [
            ("2026-03-22", "transcript", "hooli_intro.txt", "Customer: We are evaluating NovaCRM as an alternative for our cloud sales team.\nRep: Let me compare capabilities fairly with NovaCRM."),
            ("2026-04-01", "transcript", "hooli_pricing.txt", "Customer: This is too expensive for our budget.\nRep: Let me explain the long-term value and ROI."),
            ("2026-04-10", "transcript", "hooli_security.txt", "Customer: Our CISO has security and compliance concerns.\nRep: Here is our SOC 2 documentation and encryption brief."),
            ("2026-04-18", "email", "hooli_decision.txt", "Customer: Our CTO approved the security review and decided to sign the annual agreement."),
        ],
    )

    # Deal 4: Initech CRM (lost, discount + delayed response + missed follow-up)
    create_deal(
        c_initech,
        "Initech CRM",
        200000,
        "lost",
        "closed_lost",
        rep1,
        "Lost after reactive discounting failed to address executive value.",
        [
            ("2026-01-19", "transcript", "initech_call1.txt", "Customer: We require automated call summaries and Salesforce sync."),
            ("2026-02-01", "transcript", "initech_pricing.txt", "Customer: This is too expensive for our budget.\nRep: I can offer a discount right away."),
            ("2026-02-12", "crm_note", "initech_delay.txt", "Customer: No reply for two weeks; delayed response from Procurement Manager.\nFollow-up: Overdue ROI summary not delivered on 2026-02-10."),
            ("2026-02-25", "email", "initech_loss.txt", "Customer: Our Procurement Manager cancelled the evaluation due to budget priorities."),
        ],
    )

    # Deal 5: Umbrella Analytics (lost, discount + security + competitor)
    create_deal(
        c_umbrella,
        "Umbrella Analytics",
        250000,
        "lost",
        "closed_lost",
        rep2,
        "Lost to ShieldOps during security and discount stall.",
        [
            ("2026-01-28", "transcript", "umbrella_discovery.txt", "Customer: We are comparing with ShieldOps for regulated biotech workflows."),
            ("2026-02-10", "transcript", "umbrella_pricing.txt", "Customer: This is too expensive for our budget.\nRep: I can offer a discount right away."),
            ("2026-02-19", "transcript", "umbrella_sec.txt", "Customer: Our Security Officer has compliance and data protection concerns."),
            ("2026-03-04", "crm_note", "umbrella_loss.txt", "Customer: Security Officer sign-off stalled and we selected ShieldOps."),
        ],
    )

    # Deal 6: Stark Rollout (active, competitor comparison + security + approval)
    create_deal(
        c_stark,
        "Stark Rollout",
        600000,
        "active",
        "proposal",
        rep1,
        None,
        [
            ("2026-10-12", "transcript", "stark_intro.txt", "Customer: We prefer cloud deployment with strict audit logging."),
            ("2026-11-01", "transcript", "stark_pricing.txt", "Customer: This is too expensive for our budget.\nRep: Let me compare features with the alternative."),
            ("2026-11-08", "transcript", "stark_comp.txt", "Customer: We are evaluating ApexCloud alongside your platform.\nRep: I will send a side-by-side comparison matrix."),
            ("2026-11-14", "email", "stark_sec.txt", "Customer: Our IT Manager has data security questions; CTO approval is pending."),
        ],
    )

    # Deal 7: Globex EU Expansion (won, long-term value + phased pricing -> makes long-term value n=3 closed!)
    create_deal(
        c_globex,
        "Globex EU Expansion",
        180000,
        "won",
        "closed_won",
        rep2,
        "Won with phased rollout pricing and EU data residency proof.",
        [
            ("2026-05-03", "transcript", "globex_eu_1.txt", "Customer: We require EU data residency and GDPR compliance."),
            ("2026-05-11", "transcript", "globex_eu_2.txt", "Customer: The upfront cost is too expensive for Q2 budget.\nRep: Let me explain the long-term value and ROI across your European hubs."),
            ("2026-05-19", "email", "globex_eu_3.txt", "Customer: Can we split the price into two milestones?\nRep: Yes, let us use a phased pricing rollout.\nCustomer: We also need ISO 27001 proof.\nRep: Here is our SOC 2 documentation."),
            ("2026-05-27", "crm_note", "globex_eu_4.txt", "Customer: CFO approved the phased contract and signed."),
        ],
    )

    # Deal 8: Stark Freight Automation (active, shares lost-deal discount + security patterns!)
    d_stark2 = create_deal(
        c_stark,
        "Stark Freight Automation",
        340000,
        "active",
        "discovery",
        rep2,
        None,
        [
            ("2026-11-18", "transcript", "stark_freight_1.txt", "Customer: We are looking at ShieldOps as an alternative for dispatch analytics."),
            ("2026-11-22", "transcript", "stark_freight_2.txt", "Customer: Your quote of $340k exceeds our budget; can we get a discount?\nRep: Let me review options before offering a discount."),
            ("2026-11-28", "email", "stark_freight_3.txt", "Customer: Our Security Officer needs data protection verification."),
            ("2026-12-03", "crm_note", "stark_freight_4.txt", "Customer: Delayed response from Procurement Manager; overdue follow-up noted.\nFollow-up: Overdue security questionnaire response."),
        ],
    )

    # Add an overdue follow-up task explicitly for demonstration
    db.add(
        FollowUpTask(
            deal_id=d_abc.id,
            title="Schedule executive alignment call with ABC Sales Director",
            owner_role="Sales Rep",
            due_date=date(2026, 11, 1),
            status="overdue",
            is_missed=True,
            source_quote="Sales Director approval is pending.",
        )
    )
    db.add(
        FollowUpTask(
            deal_id=d_stark2.id,
            title="Send EU & US data residency security brief to Stark Security Officer",
            owner_role="Sales Rep",
            due_date=date(2026, 12, 10),
            status="open",
            is_missed=False,
            source_quote="Security Officer needs data protection verification.",
        )
    )

    db.flush()
    refresh_deal_risk_alerts(db, d_abc.id)
    refresh_deal_risk_alerts(db, d_stark2.id)

    # Mark routine historical seed ingestion notifications as read so actionable risks stand out
    for notif in db.scalars(select(Notification).where(Notification.event_type == "interaction_processed")).all():
        notif.is_read = True

    create_notification(
        db,
        event_type="pending_approval_overdue",
        title="Pending Sales Director approval on ABC Technologies",
        message="Enterprise Software Deal ($500,000) has had pending Sales Director approval since 2026-10-20.",
        severity="high",
        deal_id=d_abc.id,
        user_id=rep1.id,
    )
    log_audit(
        db,
        user=admin,
        action="seed_demo_data",
        entity="system",
        entity_id="demo",
        after_summary={"customers": 6, "deals": 8, "interactions": 32},
    )
    db.commit()
    return {"seeded": 1, "customers": 6, "deals": 8, "interactions": 32}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed or reset DealMind AI demo database.")
    parser.add_argument("--reset", action="store_true", help="Drop and recreate tables before seeding.")
    args = parser.parse_args()
    with db_session.SessionLocal() as session:
        summary = seed_database(session, reset=args.reset)
        print(f"Seed complete: {summary}")
