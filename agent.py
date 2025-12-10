from dotenv import find_dotenv, load_dotenv
from langchain_gigachat.chat_models.gigachat import GigaChat
from langchain_mcp_adapters.tools import load_mcp_tools
from langchain.agents import create_agent
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

load_dotenv(find_dotenv())

class LLM_Agent:
    def __init__(self):
        self.agent = None
        self.stdio_ctx = None
        self.session_ctx = None
        self.session = None

    async def init(self):
        # Параметры mcp-сервера
        self.server_params = StdioServerParameters(
            command="python",
            args=["mcp_server.py"],
        )

        # Открываем соединение MCP
        self.stdio_ctx = stdio_client(self.server_params)
        self.read, self.write = await self.stdio_ctx.__aenter__()
        self.session_ctx = ClientSession(self.read, self.write)
        self.session = await self.session_ctx.__aenter__()
        await self.session.initialize()
        self.tools = await load_mcp_tools(self.session)

        # Инициализируем модель GigaChat
        self.model = GigaChat(model="GigaChat-2",
                              streaming=False,
                              max_tokens=8000,
                              timeout=600,
                              verify_ssl_certs=False)
        self.agent = create_agent(self.model, self.tools)
        print("LLM_Agent готов к работе!")

    async def get_agent_response(self, text):
        if self.agent is None:
            raise Exception("LLM_Agent не инициализирован. Сначала вызовите await init()")
        agent_response = await self.agent.ainvoke({
                "messages": [
                    {
                        "role":"system",
                        "content":"Ты голосовой ассистент, который помогает пользователю решать его задачи. "
                                  "Старайся отвечать кратко и сухо. Не используй в ответах спецсимволы"
                    },
                    {
                        "role": "user",
                        "content": text
                    }
                ]
            })
        print (agent_response['messages'][-1].content.replace('$', ''))
        return agent_response['messages'][-1].content.replace('$', '')

    async def shutdown(self):
        await self.session_ctx.__aexit__(None, None, None)
        await self.stdio_ctx.__aexit__(None, None, None)

llm_agent = LLM_Agent()
