import re
with open('frontend/src/services/api.ts', 'r', encoding='utf-8') as f:
    c = f.read()
c = re.sub(r'const fallback = \(\): RagSource\[\] => \[.*?\];', 'const fallback = (): RagSource[] => [];', c, flags=re.DOTALL)
c = re.sub(r'await sleep\(580\);.*?return \{.*?sources: \[.*?\];\n  \};', '  await sleep(580);\n  return {\n    session_id: sessionId,\n    tools_used: [],\n    reply: "Offline: Chatbot data is currently unavailable.",\n    sources: [],\n  };', c, flags=re.DOTALL)
with open('frontend/src/services/api.ts', 'w', encoding='utf-8') as f:
    f.write(c)
