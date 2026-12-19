# DealMind AI — Hackathon Demo Script

## Elevator Pitch

- **Problem:** Enterprise sales teams lose critical deal context across call transcripts, emails, and CRM notes, and often resort to reactive discounting without knowing whether past discounts actually correlated with winning or losing.
- **Solution:** DealMind AI turns unstructured deal communications into persistent, deal-scoped memory, surfaces explainable risk indicators, and learns from historical won/lost deals with strict leakage prevention and transparent small-sample honesty.
- **Innovation:** LangGraph workflows with untrusted-data prompt-injection defense, dual PostgreSQL (`pgvector`) + zero-key SQLite fallback architecture, and strict separation of verified facts (`[date · source]` citations) from correlational strategy recommendations.

---

## 3-Minute Demo Script (Flagship: ABC Technologies)

1. **Login & Workspace Overview (0:00–0:35)**
   - Open `http://localhost:3000/login` and sign in as **Admin** (`admin@dealmind.demo`).
   - Show the **Dashboard**: real database-computed KPIs (6 customers, 32 interactions, active pipeline, outcome distribution, objection frequency, and strategy win rates with sample sizes). Point out the `Local deterministic` and `Demo data` badges in the header.
2. **ABC Technologies Deal Memory & Stakeholders (0:35–1:15)**
   - Open **Deal Memory** for `ABC Technologies — Enterprise Software Deal ($500,000)`.
   - Show the 4 chronological meetings (`2026-09-01` pricing, `2026-09-15` competitor `ABC Software`, `2026-10-02` IT Manager security, `2026-10-20` discount + Sales Director pending approval).
   - Open **Stakeholders** to show the visual relationship map highlighting the Sales Director's pending approval.
3. **Grounded Intelligence Chat & Anti-Hallucination (1:15–1:55)**
   - Go to **Intelligence Chat** (`ABC Technologies`), click *"What were the customer's previous objections?"*
   - Point out the two separate panels: **Confirmed Facts** (with clickable `[2026-09-01 · meeting_1.txt]` citations opening the exact source text) and **Recommendations** (correlational only).
   - Click *"What colour is their helicopter?"* to prove DealMind AI refuses to guess (`"No stored information found for this deal."`).
4. **Objection Learning & Deal Recovery (1:55–2:35)**
   - Open **Objection Learning** (`pricing`, excluding `ABC Technologies` to prevent leakage).
   - Show `long-term value` (`3 won, 0 lost, 100%, moderate: association only`) vs `discount` (`0 won, 2 lost, 0%, limited (<3 closed deals): treat as a hint, not a finding`), plus the Wilson 95% confidence interval and transparent formulas panel.
   - Open **Deal Recovery** to show `ABC Technologies` flagged because it shares the `discount` / `pricing` pattern seen in lost deals (`Initech CRM` & `Umbrella Analytics`).
5. **Instant 13-Section Pre-Call Briefing (2:35–3:00)**
   - Open **Pre-Call Briefing** for `ABC Technologies`, show all 13 structured sections and click **Export PDF** to download a ready-to-share brief.

---

## 5-Minute Extended Demo Additions

- **3:00–3:45 (Upload & Fact Review):** Upload `backend/app/seed/demo_transcripts/sample_enterprise_call.txt` on `/upload`, show structured 15-field extraction (and note unknown amounts remain `null`, never `0`), then confirm a fact in **Deal Memory**.
- **3:45–4:25 (Live Learning Loop):** Open `Stark Rollout`, update its outcome via **Update Outcome**, and show **Dashboard** & **Deal Recovery** update immediately.
- **4:25–5:00 (RBAC & Security):** Sign out, log in as **Sales Rep 2** (`rep2@dealmind.demo`) to show `ABC Technologies` is completely invisible in Deals, Memory Search, and Global Search, then log in as **Viewer** to show read-only protection.

---

## Expected Judge Q&A & Responsible-AI Notes

- **"Does it require cloud API keys or paid models to demo?"** No — it runs 100% locally in deterministic mode (`local-deterministic`) and seamlessly switches to Azure AI Foundry when configured.
- **"How do you prevent AI hallucination and prompt injection?"** Transcripts are wrapped as `<UNTRUSTED_DATA>`, quote verification drops any extracted quote absent from source text, and Chat separates verified `[date · source]` facts from statistics computed in Python.
- **"Are win rates predictive?"** No. DealMind AI explicitly marks small samples (`n < 3`) as hints and displays non-causation disclaimers everywhere.
