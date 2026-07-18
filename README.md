SLA Performance
Solução Desenvolvida

Este projeto demonstra uma solução completa de Business Intelligence utilizando Python e QlikView, contemplando:

Pipeline de tratamento e padronização de dados em Python;
Modelagem dimensional;
Geração automática de arquivos QVD;
Dashboard analítico desenvolvido em QlikView;
Documentação técnica da solução;
Documento de Insights e análises.
Conteúdo do Projeto

O pacote contém:

pipeline.py (código-fonte da pipeline);
SLA_Performance.exe (versão compilada da pipeline);
Gera_Carga.qvw;
Dashboard Executiva.qvw;
carga_qlik.bat;
config.json;
Dados_Chamado.xlsx;
Documentação do projeto.
Instalação
1. Download

Extraia o conteúdo do projeto.

2. Estrutura

Crie a pasta:

C:\SLA_Performance

Copie todos os arquivos do projeto para essa pasta.

3. Configuração

Caso deseje utilizar outra planilha de origem, altere o arquivo config.json, informando:

caminho da planilha;
nome da aba;
demais parâmetros necessários para execução da pipeline.

Por padrão, a planilha utilizada possui a aba:

Dados
4. Execução da Pipeline

Existem duas formas de executar a solução.

Opção 1 (Recomendada)

Execute como Administrador:

SLA_Performance.exe
Opção 2

Abra o arquivo

pipeline.py

em sua IDE preferida (Visual Studio Code, PyCharm etc.) e execute normalmente.

5. Atualização do QlikView

Após a geração dos arquivos CSV pela pipeline, execute:

Gera_Carga.qvw

Em seguida, abra:

Dashboard Executiva.qvw

ou utilize:

carga_qlik.bat

para automatizar o processo.

Importante

Este projeto não acompanha o QlikView Desktop.

Para executar a aplicação, é necessário possuir uma instalação do QlikView Desktop 12 ou superior.

Caso não tenha o software instalado, faça o download diretamente no portal oficial da Qlik e instale uma versão compatível antes de abrir os arquivos .qvw.

6. Documentação

Antes de explorar o projeto, recomenda-se a leitura dos documentos:

Documentação Técnica;
Arquitetura da Solução;
Insights e Considerações.

Esses documentos apresentam a arquitetura implementada, as decisões técnicas adotadas e os principais indicadores desenvolvidos.

7. Dashboard

Após concluir as etapas anteriores, abra:

Dashboard Executiva.qvw

O dashboard será carregado utilizando os arquivos QVD gerados automaticamente pela pipeline.
