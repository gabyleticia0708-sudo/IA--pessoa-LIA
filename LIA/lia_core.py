import json


async def stream_reply(client, base_url, model, messages):
    payload = {
        "model": model,
        "messages": messages,
        "stream": True,
        "keep_alive": "2m",
        "options": {"num_ctx": 4096},
    }
    has_text = False
    async with client.stream("POST", base_url + "/api/chat", json=payload) as response:
        if response.status_code == 404:
            raise RuntimeError("Modelo ausente. Execute ollama pull " + model)
        if response.status_code != 200:
            raise RuntimeError(f"Ollama retornou erro {response.status_code}. Consulte o terminal da LIA.")
        async for line in response.aiter_lines():
            if not line.strip():
                continue
            try:
                event = json.loads(line)
                if event.get("error"):
                    raise RuntimeError(str(event["error"]))
                token = event.get("message", {}).get("content", "")
                if token:
                    has_text |= bool(token.strip())
                    yield token
                if event.get("done") is True:
                    if has_text:
                        return
                    break
            except (ValueError, AttributeError) as error:
                raise RuntimeError("O Ollama enviou uma resposta inválida.") from error
    raise RuntimeError("Resposta incompleta. Envie sua mensagem novamente.")


async def conversation(client, base_url, model, prompt, user, connect, clock):
    from contextlib import closing

    with closing(connect()) as conn:
        history = conn.execute(
            "SELECT role, content FROM messages ORDER BY id DESC LIMIT 16"
        ).fetchall()
    messages = [{"role": "system", "content": prompt}]
    messages.extend({"role": role, "content": text} for role, text in reversed(history))
    messages.append(user)
    parts = []
    async for token in stream_reply(client, base_url, model, messages):
        parts.append(token)
        yield token
    with closing(connect()) as conn, conn:
        conn.executemany(
            "INSERT INTO messages(role, content, created) VALUES(?,?,?)",
            [(user["role"], user["content"], clock()), ("assistant", "".join(parts), clock())],
        )
