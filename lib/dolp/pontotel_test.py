#!/usr/bin/env python3
#20261208 - teste de comunicação com a api do pontotel;
"""teste simples de comunicação com a api do pontotel;

fluxo:
  1. autentica em https://api.pontotel.com.br/pontotel/api/v4/login/
  2. usa o token para buscar 1 colaborador em /pontotel/api/v4/empregados

uso:
  python3 lib/dolp/pontotel_test.py

as credenciais são lidas do arquivo .env na raiz do projeto
(USERNAME_API_PONTOTEL e PASSWORD_API_PONTOTEL).
opcionalmente, PONTOTEL_CPF_CLIENTE (quando a conta tem mais de um cliente/cnpj).
"""

import base64
import json
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

kRAIZ_PROJETO = Path(__file__).resolve().parents[2]
kAUTH_URL = "https://api.pontotel.com.br/pontotel/api/v4/login/"
kEMPREGADOS_URL = "https://gestao.pontotel.com.br/pontotel/api/v4/empregados"
kTIMEOUT = 30


def carregarEnv() -> None:
    load_dotenv(kRAIZ_PROJETO / ".env")  # carrega o .env da raiz do projeto;


def infoToken(token: str) -> str:
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload))
        emissor = claims.get("iss", "?")
        return f"token_use={claims.get('token_use')} iss={emissor}"
    except Exception:
        return "token opaco"


def main() -> int:
    carregarEnv()

    email = os.environ.get("USERNAME_API_PONTOTEL")
    senha = os.environ.get("PASSWORD_API_PONTOTEL")
    cpf = os.environ.get("PONTOTEL_CPF_CLIENTE")

    if not email or not senha:
        print("[ERRO] USERNAME_API_PONTOTEL / PASSWORD_API_PONTOTEL não encontrados no .env")
        return 1

    corpo_login = {"email": email, "senha": senha}
    if cpf:
        corpo_login["cpf_cliente"] = cpf

    # 1) autenticação;
    print(f"[1/2] Autenticando como {email} ...")
    try:
        resp = requests.post(
            kAUTH_URL,
            json=corpo_login,
            timeout=kTIMEOUT,
        )
    except requests.RequestException as erro:
        print(f"[ERRO] Falha de conexão na autenticação: {erro}")
        return 1

    print(f"      HTTP {resp.status_code}")
    if not resp.ok:
        print(f"[ERRO] Corpo da resposta: {resp.text[:500]}")
        return 1

    dados = resp.json()
    token = dados.get("access_token") or dados.get("token")
    if not token:
        print(f"[ERRO] Resposta sem token. Corpo: {dados}")
        return 1

    print(f"      Autenticação OK, token recebido ({infoToken(token)}).")

    # 2) requisição autenticada simples;
    print("[2/2] Buscando 1 colaborador em /empregados ...")
    try:
        resp = requests.get(
            kEMPREGADOS_URL,
            headers={
                "Authorization": f"Bearer {token}",
                "User-Agent": "Mozilla/5.0",
            },
            params={"pagina": 0, "por-pagina": 1, "detalhar": True},
            timeout=kTIMEOUT,
        )
    except requests.RequestException as erro:
        print(f"[ERRO] Falha de conexão na consulta: {erro}")
        return 1

    print(f"      HTTP {resp.status_code}")
    if not resp.ok:
        corpo = resp.text[:500]
        if resp.status_code == 401:
            print("[ERRO] 401: a autenticação passou, mas a API recusou o token.")
            print("       Causas comuns:")
            print("       - IP de origem não liberado (allowlist) no PontoTel")
            print("       - integração/API não habilitada para esta conta")
            print("       - token exigido diferente (ex.: access token / chave de API)")
            print(f"       Resposta: {corpo}")
        else:
            print(f"[ERRO] Corpo da resposta: {corpo}")
        return 1

    corpo = resp.json()
    total = corpo.get("total")
    itens = corpo.get("itens") or []
    primeiro = itens[0].get("nome") if itens else None

    print(f"      Total de colaboradores: {total}")
    if primeiro:
        print(f"      Primeiro colaborador: {primeiro}")

    print("\n[OK] Comunicação com a API do PontoTel funcionando.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
