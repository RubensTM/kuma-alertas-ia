# Alertas do Uptime Kuma explicados por IA local

Quando um site cai, o [Uptime Kuma](https://github.com/louislam/uptime-kuma) avisa no chat da equipe.
O problema é que a mensagem vem crua (`connect ETIMEDOUT ...`). Esta ponte pega o alerta,
pede para uma **IA rodando localmente** ([Ollama](https://ollama.com)) explicar o erro em 3 frases
e manda a mensagem já explicada para o chat.

```
Uptime Kuma ──webhook──▶ ponte.py ──▶ Ollama (llama3.2)
                             │
                             └──────▶ webhook do chat (Zoho Cliq, Slack, Discord, Google Chat)
```

Exemplo do que chega no chat:

```
🔴 FORA DO AR: Site de exemplo
https://exemplo.com.br
Erro: connect ETIMEDOUT 203.0.113.10:443

Análise da IA:
1. O servidor não respondeu dentro do tempo limite.
2. Causa provável: servidor ou hospedagem fora do ar, ou bloqueio de rede.
3. Primeiro passo: testar o acesso direto ao servidor e ver o painel da hospedagem.
```

## Por que IA local
- Os dados dos alertas não saem da rede (nada vai para API de terceiros).
- Sem custo por mensagem.
- Se a IA estiver fora do ar, o alerta chega mesmo assim, só sem a análise.

## Como usar
1. Instale o Ollama e baixe o modelo: `ollama run llama3.2`
2. Defina as variáveis (veja `.env.exemplo`) e rode:
   ```
   python ponte.py
   ```
3. No Uptime Kuma, crie uma notificação **Webhook** apontando para
   `http://IP-DA-MAQUINA:5000/?token=SEU_PONTE_TOKEN` (formato *Preset - application/json*).
4. Para testar sem o Kuma:
   ```
   curl -X POST -H "Content-Type: application/json" -d @payload_teste.json "http://localhost:5000/?token=SEU_PONTE_TOKEN"
   ```

`FORMATO=text` serve para Zoho Cliq, Slack e Google Chat (`{"text": ...}`); use `FORMATO=discord` para Discord.

## Segurança
- Sempre defina `PONTE_TOKEN`: sem ele, qualquer um que alcance a porta pode mandar mensagens para o seu chat.
- Não coloque a URL do webhook no código nem no Git (use variável de ambiente).
- Rode a ponte na mesma rede do Uptime Kuma; evite expor a porta na internet.

## Feito com
Python (só biblioteca padrão) · Ollama · Uptime Kuma
