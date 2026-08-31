from pyModbusTCP.client import ModbusClient

IP_FONTE = "172.20.10.8"

def diagnostico_modbus():
    print(f"[*] Iniciando conexão Modbus TCP em {IP_FONTE}:502...")
    
    # Configura o cliente (auto_open gerencia a conexão TCP)
    cliente = ModbusClient(host=IP_FONTE, port=502, auto_open=True, timeout=3)

    # Tenta estabelecer o handshake TCP na porta 502
    if cliente.open():
        print("[+] SUCESSO! Porta 502 aberta. Servidor Modbus da Fronius detectado.")
        
        # Tenta ler 10 registradores a partir do endereço 0
        # Na maioria das fontes, o mapa de dados fica no bloco 4xxxx (offset 0)
        registradores = cliente.read_holding_registers(0, 10)
        
        if registradores:
            print(f"[+] DADOS LIDOS (Endereços 0 a 9): {registradores}")
            print("[*] O caminho industrial está totalmente livre para extração de dados!")
        else:
            print("[-] CONECTOU, MAS NÃO LEU.")
            print("    A porta está aberta, mas o bloco 0 não existe ou está bloqueado.")
            print("    O mapa de registradores pode começar em outro *offset* (ex: 1000).")
            
        cliente.close()
    else:
        print("[-] FALHA NA CONEXÃO.")
        print("    A porta 502 está fechada. O protocolo Modbus TCP está desativado no painel da fonte ou não foi licenciado para essa máquina.")

if __name__ == "__main__":
    diagnostico_modbus()