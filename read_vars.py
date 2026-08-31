import asyncio
from asyncua import Client

OPC_URL = "opc.tcp://172.20.10.8:4840"
TERMO_DE_BUSCA = "PLC_PRG"

async def buscar_variaveis(nodo, nivel=0, nivel_maximo=10):
  if nivel > nivel_maximo:
    return

  try:
    filhos = await nodo.get_children()
    for filho in filhos:
      nome = await filho.read_browse_name()
      node_id = filho.nodeid.to_string() 
      
      # Se o termo de busca estiver no nome ou no ID, ele imprime
      if TERMO_DE_BUSCA.lower() in nome.Name.lower() or TERMO_DE_BUSCA.lower() in node_id.lower():
        espaco = " " * nivel
        print(f"{espaco}{nome.Name} | NodeId: {node_id}")
      
      # Mergulha no próximo nível
      await buscar_variaveis(filho, nivel + 1, nivel_maximo)
          
  except Exception:
    pass

async def main():
  async with Client(url=OPC_URL) as client:
    print(f"Conectado a {OPC_URL}")
    print(f"Buscando por: '{TERMO_DE_BUSCA}'...\n")
    
    pasta_objetos = client.get_objects_node()
    await buscar_variaveis(pasta_objetos)
    print("\nBusca finalizada.")

if __name__ == "__main__":
    asyncio.run(main())