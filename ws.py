import asyncio
import aiohttp
import struct
import json
import paho.mqtt.client as mqtt
from datetime import datetime

IP_FONTE = "69.68.65.126"
LOGIN_URL = f"https://{IP_FONTE}/login"
WS_URL = f"wss://{IP_FONTE}/WSspeedNet"

USERNAME = "admin"
PASSWORD = "Greenbrier2@26"

MQTT_BROKER = "69.68.65.181" 
MQTT_PORT = 1883
MQTT_TOPIC = "gbnexus/maquina/fortis_01/telemetria"

def log(msg):
    hora = datetime.now().strftime("%H:%M:%S")
    print(f"[{hora}] {msg}")

class FroniusSpeedNet:
    def __init__(self):
        self.seq_out = 1
        self.estado_maquina = {
            "corrente_A": 0.0,
            "tensao_V": 0.0,
            "arame_m_min": 0.0,
            "tempo_arco_h": 0.0
        }
        self.conectado = False
        
        self.mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        try:
            self.mqtt_client.connect(MQTT_BROKER, MQTT_PORT, 60)
            self.mqtt_client.loop_start()
            log(f"[+] Conectado ao Broker MQTT em {MQTT_BROKER}:{MQTT_PORT}")
        except Exception as e:
            log(f"[-] Aviso: Não conectou ao MQTT: {e}")

    async def enviar(self, ws, payload_bytes):
        tamanho_total = 24 + len(payload_bytes)
        header = struct.pack('<IBHB', tamanho_total, 100, self.seq_out, 0)
        pacote = header + payload_bytes + (b'\x00' * 20)
        await ws.send_bytes(pacote)
        self.seq_out += 1

    async def inscrever_tags(self, ws):
        await self.enviar(ws, b"F213,4294967294;")
        xml = '<notifications><a uid="154"/><a uid="155"/><a uid="156"/><a uid="167"/></notifications>'
        xml_bytes = xml.encode('utf-8')
        payload_f8 = b"F8," + b"\x02" + struct.pack('<I', len(xml_bytes)) + xml_bytes + b";"
        await self.enviar(ws, payload_f8)
        self.conectado = True
        log("[+] Telemetria habilitada. Publicando via MQTT...")

    async def relogio_1hz(self):
        while True:
            if self.conectado:
                payload_json = json.dumps(self.estado_maquina)
                self.mqtt_client.publish(MQTT_TOPIC, payload_json)
            await asyncio.sleep(1.0)

    async def conectar_e_escutar(self):
        """Bloco totalmente isolado: garante que o Garbage Collector destrua conexões fantasmas"""
        # force_close=True impede que o socket fique preso no SO quando a máquina chutar a conexão
        connector = aiohttp.TCPConnector(ssl=False, force_close=True)
        jar = aiohttp.CookieJar(unsafe=True)
        
        async with aiohttp.ClientSession(connector=connector, cookie_jar=jar) as session:
            log(f"[*] Autenticando...")
            payload_login = {"username": USERNAME, "password": PASSWORD}
            headers_login = {'Content-Type': 'application/x-www-form-urlencoded'}
            
            async with session.post(LOGIN_URL, data=payload_login, headers=headers_login) as resp:
                if resp.status == 200:
                    log("[+] Login OK.")
                else:
                    log(f"[-] Erro ao logar (HTTP {resp.status}).")
                    return
                    
            log(f"[*] Conectando ao WebSocket...")
            # max_msg_size=0 impede falhas se a máquina enviar um pacote gigante de atualização após você girar o botão
            async with session.ws_connect(WS_URL, protocols=['binary'], autoclose=False, autoping=True, max_msg_size=0) as ws:
                log("[+] WebSocket Binário conectado!\n")
                
                # Substituímos o "async for" por um leitor granular de eventos
                while True:
                    msg = await ws.receive()
                    
                    if msg.type == aiohttp.WSMsgType.BINARY:
                        payload = msg.data[8:]
                        
                        if payload.startswith(b"F15"):
                            await self.enviar(ws, b"F15=;")
                        if payload.startswith(b"F5"):
                            await self.enviar(ws, b"F5=;")
                            if not self.conectado:
                                await self.inscrever_tags(ws)
                        
                        # Filtro inteligente: ignora comandos F conhecidos, apita apenas para comportamentos novos
                        if payload.startswith(b"F") and not (
                            payload.startswith(b"F15") or 
                            payload.startswith(b"F5") or 
                            payload.startswith(b"F8") or 
                            payload.startswith(b"F213")
                        ):
                            texto_limpo = ''.join([chr(b) if 32 <= b <= 126 else '.' for b in payload[:30]])
                            log(f"[?] Comando atípico da máquina: {texto_limpo}")
                        
                        # Decodificador Float32
                        idx = 0
                        while idx < len(payload):
                            if payload[idx:idx+1] == b'N':
                                idx += 1
                                id_bytes = bytearray()
                                while idx < len(payload) and payload[idx:idx+1] != b'=':
                                    id_bytes.append(payload[idx])
                                    idx += 1
                                    
                                if idx >= len(payload): break
                                try:
                                    tag_id = int(id_bytes.decode('ascii'))
                                except:
                                    tag_id = 0
                                idx += 1
                                
                                if idx + 4 <= len(payload):
                                    valor = struct.unpack('<f', payload[idx:idx+4])[0]
                                    idx += 4
                                    if tag_id == 154: self.estado_maquina["corrente_A"] = round(valor, 2)
                                    if tag_id == 155: self.estado_maquina["tensao_V"] = round(valor, 2)
                                    if tag_id == 156: self.estado_maquina["arame_m_min"] = round(valor, 2)
                                    if tag_id == 167: self.estado_maquina["tempo_arco_h"] = round(valor, 2)
                            else:
                                idx += 1
                                
                    elif msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.CLOSING):
                        log(f"[-] O servidor solicitou um desligamento. (Giro de botão/Override Físico)")
                        break
                    elif msg.type == aiohttp.WSMsgType.ERROR:
                        log(f"[-] Erro físico no túnel de comunicação.")
                        break

    async def loop_principal(self):
        log("[*] Iniciando o Driver Autônomo Fronius (GBNexus) - V3 Resiliente...")
        asyncio.create_task(self.relogio_1hz())
        
        while True:
            try:
                self.conectado = False
                self.seq_out = 1
                
                # Dispara a conexão. Se a máquina derrubar a porta, a função "morre" e limpa a memória com segurança.
                await self.conectar_e_escutar()
                
            except Exception as e:
                # Caso a rede caia (cabo desconectado)
                log(f"[-] Queda de rede detectada: {type(e).__name__} - {e}")
                
            self.conectado = False
            log("[*] Aguardando a máquina se reestabilizar. Reconectando em 3 segundos...\n")
            await asyncio.sleep(3.0)

if __name__ == "__main__":
    import sys
    if sys.platform == 'win32':
        import warnings
        warnings.simplefilter("ignore", DeprecationWarning)
        import asyncio
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    
    driver = FroniusSpeedNet()
    try:
        asyncio.run(driver.loop_principal())
    except KeyboardInterrupt:
        print("\n[*] Driver encerrado pelo usuário.")