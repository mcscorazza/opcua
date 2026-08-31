const puppeteer = require('puppeteer');

(async () => {
  console.log("[*] Iniciando robô de extração para a GBNexus...");
  
  const browser = await puppeteer.launch({ 
      headless: true, 
      acceptInsecureCerts: true,
      args: [
          '--ignore-certificate-errors',
          '--ignore-certificate-errors-spki-list',
          '--no-sandbox',
          '--disable-web-security'
      ]
  });
  
  const page = await browser.newPage();


  // 1. OUVINDO O NAVEGADOR: Isso vai imprimir no seu Node qualquer erro que der lá dentro
  page.on('console', msg => console.log(`[CONSOLE DA FONTE]: ${msg.text()}`));

  console.log("[*] Acessando o painel da Fortis...");
  
  await page.goto('https://172.20.10.8/actualSystemData.html', { waitUntil: 'networkidle2' });

  console.log("[*] Preenchendo formulário de login no DOM...");

  try {
      // 1. Espera o campo de usuário aparecer na tela (ajuste o seletor se necessário)
      // Você pode inspecionar a tela de login (F12) para pegar o ID exato, ex: '#username'
      await page.waitForSelector('input[type="text"]', { timeout: 5000 });
      
      // 2. Digita as credenciais
      await page.type('input[type="text"]', 'admin'); // Substitua pelo usuário real
      await page.type('input[type="password"]', 'Greenbrier2@26');
      
      // 3. Clica no botão de login (ajuste a classe ou ID do botão)
      await page.click('button'); // Se houver mais de um botão, use o ID específico, ex: page.click('#btnLogin')

      console.log("[*] Login clicado. Aguardando o painel carregar...");
      
      // 4. Aguarda a transição de tela após o login
      await page.waitForNavigation({ waitUntil: 'networkidle2' });
      
  } catch (err) {
      console.log("[-] Formulário de login não encontrado ou já logado. Tentando seguir...");
  }

  // 2. TIRANDO FOTO: Vamos ver o que está na tela (vai salvar um arquivo .png na sua pasta)
  await page.screenshot({ path: 'tela_fortis_debug.png' });
  console.log("[*] Screenshot salvo como 'tela_fortis_debug.png'. Verifique a imagem!");

  console.log("[*] Aguardando o motor SpeedNet ser carregado pela máquina...");

  try {
      // 3. ESPERA INTELIGENTE: Só injeta o espião QUANDO o objeto existir
      await page.waitForFunction('window.SPEEDNETSOCKET !== undefined', { timeout: 10000 });
      console.log("[+] SpeedNet detectado! Injetando espião...");

      await page.exposeFunction('enviarParaNodeRed', (payload) => {
          console.log("[DADO RECEBIDO]:", JSON.stringify(payload));
      });

     await page.evaluate(() => {
      if (window.SPEEDNETSOCKET) {
          window.SPEEDNETSOCKET.addlistener("SystemDataNotification", function(dados) {
              // Só envia para o Node-RED se o array tiver conteúdo!
              if (dados && dados.length > 0) {
                  window.enviarParaNodeRed(dados);
              }
          });
          console.log("Espião atachado com filtro de ruído ativado!");
      }
  });

  } catch (error) {
      console.log("[-] TIMEOUT: O objeto SPEEDNETSOCKET não apareceu em 10 segundos.");
      console.log("    Abra a imagem 'tela_fortis_debug.png' para ver onde o robô travou.");
  }

  // Não fechamos o browser para ele continuar escutando
})();