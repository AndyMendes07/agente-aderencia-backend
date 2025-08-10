# -*- coding: utf-8 -*-
import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from openai import OpenAI
from prompts import AGENT_SYSTEM_PROMPT

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

if not OPENAI_API_KEY:
    raise RuntimeError("Defina OPENAI_API_KEY no ambiente (.env).")

# OpenAI client
client = OpenAI(api_key=OPENAI_API_KEY)

# FastAPI app
app = FastAPI(title="Agente de Aderência – Comercial", version="1.0.0")

# ------------ CORS (travado por domínio) ------------
# Configure a env FRONTEND_ORIGINS no Render (e.g.:
# "https://agente-aderencia-frontend.onrender.com,http://127.0.0.1:5500")
_frontend_origins = os.getenv(
    "FRONTEND_ORIGINS",
    "http://127.0.0.1:5500,http://localhost:5500"  # fallback dev
)
ALLOWED_ORIGINS = [o.strip() for o in _frontend_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["POST", "OPTIONS", "GET"],
    allow_headers=["*"],
)
# ----------------------------------------------------

class AnalyzeRequest(BaseModel):
    candidato: str = Field(..., description="Nome do candidato")
    vaga: str = Field(..., description="Título da vaga")
    descricao_vaga: str = Field(..., description="Descrição completa da vaga")
    relato: str = Field(..., description="Transcrição da entrevista ou currículo")
    pedir_insights: bool = Field(False, description="Se True, inclui bloco de insights ao entrevistador")

class AnalyzeResponse(BaseModel):
    output: str

def build_user_prompt(payload: AnalyzeRequest) -> str:
    base = f"""
[CONTEXT]
Candidato: {payload.candidato.strip() or 'Informação não fornecida'}
Vaga: {payload.vaga.strip() or 'Informação não fornecida'}

[DESCRIÇÃO DA VAGA]
{payload.descricao_vaga.strip() or 'Informação não fornecida'}

[RELATO / CV]
{payload.relato.strip() or 'Informação não fornecida'}

[REQUISIÇÃO]
Analise aderência técnica, comportamental e cultural com a ponderação fixa.
"""
    if payload.pedir_insights:
        base += "\n[INSIGHTS] O usuário solicitou 'insights para próximas entrevistas'. Inclua o segundo bloco.\n"
    return base

@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze(req: AnalyzeRequest):
    try:
        messages = [
            {"role": "system", "content": AGENT_SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(req)},
        ]
        completion = client.chat.completions.create(
            model=MODEL,
            temperature=0.2,
            messages=messages,
        )
        text = completion.choices[0].message.content.strip()
        return AnalyzeResponse(output=text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/healthz")
def health():
    return {"status": "ok"}

