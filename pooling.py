import asyncio
import aiohttp
import time
import json

IP_FONTE = "172.20.10.8"

# Adicionei tags estáticas (como 44 e 391) para termos certeza de que estamos lendo algo
TAGS_ALVO = {
    "44": "job_number",          # Sempre deve retornar o programa atual
    "391": "centrum_status",     # O que você testou e deu 1.3e+35
    "154": "corrente_solda_A",   # Vai retornar VAZIO se não estiver soldando
    "155": "tensao_solda_V",
    "156": "velocidade_arame",
    "184": "m1_corrente_motor",
    "408": "m1_forca_motor"
}

async def varredura_segura():
    print(f"[*] Iniciando extração (HTTPS sem validação SSL) em {IP_FONTE}...")
    
    # TCPConnector(ssl=False) é a magia que ignora o erro de certificado autoassinado
    connector = aiohttp.TCPConnector(ssl=False, limit=2)
    
    async with aiohttp.ClientSession(connector=connector) as session:
        while True:
            payload = {"timestamp": time.time()}
            
            # Executa sequencialmente para não derrubar o servidor da máquina
            for tag_id, nome in TAGS_ALVO.items():
                url = f"https://{IP_FONTE}/cgi-bin/getTag.cgi?{tag_id}&{int(time.time() * 1000)}"
                
                try:
                    async with session.get(url, timeout=2.0) as resposta:
                        if resposta.status == 200:
                            texto = await resposta.text()
                            texto_limpo = texto.strip()
                            
                            # Se a máquina retornar em branco, avisamos
                            payload[nome] = texto_limpo if texto_limpo else "VAZIO"
                        else:
                            payload[nome] = f"HTTP_ERRO_{resposta.status}"
                            
                except Exception as e:
                    # Agora ele vai te dedurar exatamente por que falhou
                    payload[nome] = f"FALHA: {type(e).__name__}"
                
                # Pausa de 50ms entre cada requisição para deixar a máquina respirar
                await asyncio.sleep(0.05)
                
            print(json.dumps(payload, indent=2))
            print("-" * 30)
            
            # Aguarda 1 segundo antes do próximo ciclo (ajuste depois se quiser mais rápido)
            await asyncio.sleep(5)

if __name__ == "__main__":
    # Evita erros de EventLoop no Windows
    import sys
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    
    asyncio.run(varredura_segura())