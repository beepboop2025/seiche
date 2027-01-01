# The small client as a container: a local MCP server over standard input and output that
# hands every question to https://api.seiche.info/mcp. It holds no engine and no data.
FROM python:3.12-slim
COPY clients/pypi /client
RUN pip install --no-cache-dir --no-compile /client && rm -rf /client && useradd --create-home seiche
USER seiche
ENTRYPOINT ["seiche-mcp"]
