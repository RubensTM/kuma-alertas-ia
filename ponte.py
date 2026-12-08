"""
Ponte Uptime Kuma -> IA local (Ollama) -> chat da equipe.

O Uptime Kuma manda o alerta para cá (webhook). Quando um monitor cai, a ponte pede
para a IA explicar o erro em poucas frases e repassa a mensagem, já explicada,
para o webhook do chat (Zoho Cliq, Slack, Discord, Google Chat...).

Só usa a biblioteca padrão do Python. Configuração por variáveis de ambiente
(veja o README e o arquivo .env.exemplo).
"""
import hmac
import json
import os
import threading
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WEBHOOK_URL = os.environ.get("WEBHOOK_URL", "")          # webhook do chat
TOKEN = os.environ.get("PONTE_TOKEN", "")                # segredo que o Kuma manda (?token=...)
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434/api/generate")
MODELO = os.environ.get("MODELO", "llama3.2")
PORTA = int(os.environ.get("PORTA", "5000"))
FORMATO = os.environ.get("FORMATO", "text")              # text (Cliq/Slack/Google Chat) ou discord
TIMEOUT_IA = int(os.environ.get("TIMEOUT_IA", "120"))

PROMPT = """Você é um assistente de infraestrutura. Chegou este alerta de monitoramento:

Monitor: {monitor}
URL: {url}
Status: FORA DO AR
Erro: {erro}
Horário: {horario}

Em português, no máximo 3 frases curtas, sem introdução:
1. O que o erro significa.
2. A causa mais provável.
3. O primeiro passo para investigar.
Não invente fatos além do que está no alerta."""


def explicar(monitor, url, erro, horario):
    """Pede a explicação para o Ollama. Se a IA falhar, devolve None (o alerta segue sem ela)."""
    corpo = json.dumps({
        "model": MODELO,
        "prompt": PROMPT.format(monitor=monitor, url=url, erro=erro, horario=horario),
        "stream": False,
    }).encode("utf-8")
    req = urllib.request.Request(OLLAMA_URL, data=corpo, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_IA) as resp:
            return json.loads(resp.read())["response"].strip()
    except Exception as e:  # IA fora do ar não pode travar o alerta
        print("IA indisponível:", e)
        return None


def montar_mensagem(payload):
    heartbeat = payload.get("heartbeat") or {}
    monitor = payload.get("monitor") or {}
    texto_kuma = payload.get("msg") or ""
    nome = monitor.get("name", "?")
    url = monitor.get("url") or monitor.get("hostname") or ""
    erro = heartbeat.get("msg", "")
    horario = heartbeat.get("localDateTime") or heartbeat.get("time", "")

    if heartbeat.get("status") == 0:  # 0 = caiu
        explicacao = explicar(nome, url, erro, horario)
        linhas = [f"🔴 FORA DO AR: {nome}", url, f"Erro: {erro}", f"Horário: {horario}"]
        if explicacao:
            linhas += ["", "Análise da IA:", explicacao]
        return "\n".join(l for l in linhas if l is not None)
    if heartbeat.get("status") == 1:  # 1 = voltou
        return f"🟢 VOLTOU: {nome}\n{url}\nHorário: {horario}"
    return texto_kuma or json.dumps(payload, ensure_ascii=False)  # teste do Kuma e outros avisos


def enviar(texto):
    corpo = {"content": texto[:1900]} if FORMATO == "discord" else {"text": texto}
    req = urllib.request.Request(WEBHOOK_URL, data=json.dumps(corpo).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        print("chat respondeu:", resp.status)


def processar(payload):
    try:
        enviar(montar_mensagem(payload))
    except Exception as e:
        print("erro ao processar alerta:", e)


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        recebido = (q.get("token") or [""])[0] or self.headers.get("X-Ponte-Token", "")
        if TOKEN and not hmac.compare_digest(recebido, TOKEN):
            self.send_response(401); self.end_headers(); return
        try:
            tamanho = min(int(self.headers.get("Content-Length", 0)), 1_000_000)
            payload = json.loads(self.rfile.read(tamanho) or b"{}")
        except Exception:
            self.send_response(400); self.end_headers(); return
        # responde na hora (o Kuma não espera a IA) e processa em segundo plano
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
        threading.Thread(target=processar, args=(payload,), daemon=True).start()

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args))


if __name__ == "__main__":
    if not WEBHOOK_URL:
        raise SystemExit("Defina WEBHOOK_URL (webhook do chat). Veja o README.")
    if not TOKEN:
        print("AVISO: sem PONTE_TOKEN, qualquer um que alcance a porta pode mandar alertas.")
    print(f"Ponte ouvindo na porta {PORTA} (modelo {MODELO})")
    ThreadingHTTPServer(("0.0.0.0", PORTA), Handler).serve_forever()
