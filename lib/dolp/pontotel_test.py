#!/usr/bin/env python3
"""Teste simples de comunicação com a API do PontoTel.

Fluxo:
  1. Autentica em https://api.pontotel.com.br/pontotel/api/v4/login/
  2. Usa o token para buscar 1 colaborador em /pontotel/api/v4/empregados

Uso:
  python3 scripts/test_pontotel_api.py

As credenciais são lidas do arquivo .env na raiz do projeto
(USERNAME_API_PONTOTEL e PASSWORD_API_PONTOTEL).
Opcionalmente, PONTOTEL_CPF_CLIENTE (quando a conta tem mais de um cliente/CNPJ).
"""

import base64
import json
import os
import sys
from pathlib import Path

import requests

AUTH_URL = "https://api.pontotel.com.br/pontotel/api/v4/login/"
EMPREGADOS_URL = "https://gestao.pontotel.com.br/pontotel/api/v4/empregados"
TIMEOUT = 30


def carregar_env(caminho: Path) -> None:
    if not caminho.exists():
        return
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        valor = valor.strip().strip('"').strip("'")
        os.environ.setdefault(chave.strip(), valor)


def info_token(token: str) -> str:
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload))
        emissor = claims.get("iss", "?")
        return f"token_use={claims.get('token_use')} iss={emissor}"
    except Exception:
        return "token opaco"


def main() -> int:
    raiz = Path(__file__).resolve().parent.parent
    carregar_env(raiz / ".env")

    email = os.environ.get("USERNAME_API_PONTOTEL")
    senha = os.environ.get("PASSWORD_API_PONTOTEL")
    cpf = os.environ.get("PONTOTEL_CPF_CLIENTE")

    if not email or not senha:
        print("[ERRO] USERNAME_API_PONTOTEL / PASSWORD_API_PONTOTEL não encontrados no .env")
        return 1

    corpo_login = {"email": email, "senha": senha}
    if cpf:
        corpo_login["cpf_cliente"] = cpf

    # 1) Autenticação
    print(f"[1/2] Autenticando como {email} ...")
    try:
        resp = requests.post(
            AUTH_URL,
            json=corpo_login,
            timeout=TIMEOUT,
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

    print(f"      Autenticação OK, token recebido ({info_token(token)}).")

    # 2) Requisição autenticada simples
    print("[2/2] Buscando 1 colaborador em /empregados ...")
    try:
        resp = requests.get(
            EMPREGADOS_URL,
            headers={
                "Authorization": f"Bearer {token}",
                "User-Agent": "Mozilla/5.0",
            },
            params={"pagina": 0, "por-pagina": 1, "detalhar": True},
            timeout=TIMEOUT,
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
