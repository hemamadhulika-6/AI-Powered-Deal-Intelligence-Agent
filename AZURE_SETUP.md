# Azure AI Foundry & Cloud Deployment Guide

This guide clearly separates **what is already implemented in DealMind AI** from **optional cloud deployment guidance**.

---

## 1. What Is Implemented in Code (`backend/app/ai/azure_foundry.py`)

DealMind AI implements `AzureFoundryChatModel` and `AzureFoundryEmbeddingModel` using the official `openai` Python SDK (`3.73.0`) and `azure-identity` (`1.27.1`):
- Supports both **Azure AI Foundry `/openai/v1/` endpoints** (via `OpenAI(base_url=...)`) and classic **Azure OpenAI deployment endpoints** (via `AzureOpenAI(...)`).
- Supports **API Key authentication** (`AZURE_AI_FOUNDRY_API_KEY`) or **Microsoft Entra ID keyless authentication** (`AZURE_USE_ENTRA_AUTH=true` using `DefaultAzureCredential` + `get_bearer_token_provider` for `https://ai.azure.com/.default`).
- Enforces configurable request timeouts (`LLM_TIMEOUT_SECONDS`), exponential backoff retries (`LLM_MAX_RETRIES`), Pydantic JSON schema validation, and automatic fallback to `LocalProvider` on outage or malformed responses.

### Configuring Azure AI Foundry Locally

1. In Azure AI Foundry (`https://ai.azure.com`), deploy:
   - A chat model (e.g., `gpt-4o` or `gpt-4o-mini`)
   - An embedding model matching `EMBEDDING_DIM=1536` (e.g., `text-embedding-3-small`)
2. Copy `.env.example` to `.env` and set:
   ```env
   AI_PROVIDER=azure_foundry
   AZURE_AI_FOUNDRY_ENDPOINT=https://<your-resource>.openai.azure.com/openai/v1/
   AZURE_AI_FOUNDRY_API_KEY=<your-api-key>
   AZURE_CHAT_DEPLOYMENT=gpt-4o-mini
   AZURE_EMBEDDING_DEPLOYMENT=text-embedding-3-small
   EMBEDDING_DIM=1536
   ```
   Or for keyless Entra ID after `az login`:
   ```env
   AI_PROVIDER=azure_foundry
   AZURE_AI_FOUNDRY_ENDPOINT=https://<your-resource>.openai.azure.com/openai/v1/
   AZURE_USE_ENTRA_AUTH=true
   AZURE_CHAT_DEPLOYMENT=gpt-4o-mini
   AZURE_EMBEDDING_DEPLOYMENT=text-embedding-3-small
   ```
3. Restart the backend and click **Test AI Connection** on the Settings page (`/settings`).

---

## 2. Optional Future Production Deployment Guidance (Not Built Into This Local Repo)

The items below are architectural recommendations for scaling DealMind AI in Azure and are **not** pre-wired in this hackathon codebase:
- **Compute Hosting:** Deploy the FastAPI backend and Next.js frontend to **Azure App Service** (Linux Python 3.11 + Node 20 runtimes) with Managed Identity enabled.
- **Database:** Provision **Azure Database for PostgreSQL – Flexible Server** (PostgreSQL 15+) and enable `pgvector` in server parameters (`azure.extensions = VECTOR`), then run `alembic upgrade head`.
- **Object Storage:** Replace local `UPLOAD_DIR` disk writes in `documents_service.py` with **Azure Blob Storage** (private container + SAS or Managed Identity).
- **Enterprise SSO:** Integrate **Microsoft Entra ID** OIDC/OAuth2 in the Next.js Auth handlers to replace the local Argon2/JWT demo login.
- **Search Scaling:** Optionally pair `pgvector` with **Azure AI Search** for multi-tenant hybrid retrieval across millions of transcripts.
