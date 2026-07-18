import json
import re
import time
import unicodedata
from datetime import datetime, time as dt_time, timedelta
from pathlib import Path
import subprocess
import numpy as np

import pandas as pd

##Caminho do arquivo testado
CONFIG_PATH = r"C:\SLA_Performance\config.json"



##Criação de func log
def registrar_log(mensagem: str, caminho_log: str) -> None:
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(caminho_log, "a", encoding="utf-8") as log:
        log.write(f"[{timestamp}] {mensagem}\n")


#Removendo acentos
def remover_acentos(texto: str) -> str:
    texto_normalizado = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in texto_normalizado if not unicodedata.combining(c))


#teste limpar cadeia, funcionou
def limpar_cadeia(valor):
    if pd.isna(valor):
        return valor

    valor = str(valor).strip()
    valor = remover_acentos(valor)
    valor = valor.upper()
    valor = re.sub(r"[^A-Z0-9]", "", valor)

    if valor in ["NCIG", "NACIG"]:
        valor = "NAOCIG"

    return valor


def limpar_texto_geral(valor):
    if pd.isna(valor):
        return valor

    valor = str(valor).strip()
    valor = re.sub(r"\s+", " ", valor)
    return valor


def converter_tempo_para_minutos(valor):
    if pd.isna(valor):
        return pd.NA

    if isinstance(valor, timedelta):
        return round(valor.total_seconds() / 60, 2)

    if isinstance(valor, dt_time):
        return round(valor.hour * 60 + valor.minute + valor.second / 60, 2)

    texto = str(valor).strip().replace(",", ".")

##Erro de divisão por 0, ajuste realizado
    if "days" in texto:
        try:
            tempo = pd.to_timedelta(texto)
            return round(tempo.total_seconds() / 60, 2)
        except Exception:
            return pd.NA

    try:
        partes = texto.split(":")
        if len(partes) == 3:
            horas, minutos, segundos = map(float, partes)
            return round(horas * 60 + minutos + segundos / 60, 2)
    except Exception:
        pass
##Ainda deu uns erros, mas agora funcionou, adicionei o float
    try:
        numero = float(texto)

        if 0 <= numero <= 1:
            return round(numero * 24 * 60, 2)

        return round(numero, 2)

    except Exception:
        return pd.NA


##Criar dimensão de calendario
def criar_dim_calendario(df, coluna_data, nome_chave, prefixo):
    datas = pd.to_datetime(df[coluna_data], errors="coerce")

    dim = pd.DataFrame()
    dim[nome_chave] = datas.dt.strftime("%Y%m%d")
    dim[f"DATA_{prefixo}"] = datas.dt.date
    dim[f"ANO_{prefixo}"] = datas.dt.year
    dim[f"MES_{prefixo}"] = datas.dt.month
    dim[f"DIA_{prefixo}"] = datas.dt.day
    dim[f"MES_ANO_{prefixo}"] = datas.dt.strftime("%Y-%m")
    dim[f"DIA_SEMANA_{prefixo}"] = datas.dt.day_name()

    dim = dim.dropna(subset=[nome_chave])
    dim = dim.drop_duplicates(subset=[nome_chave])
    dim = dim.sort_values(by=nome_chave)

    return dim



##Regressão linear simples usando NumPy
def projetar_com_numpy(anos, valores, ano_projecao=2026):
    """
    Calcula uma projeção exploratória por regressão linear simples.

    É necessário ter pelo menos dois anos com valores válidos.
    Caso contrário, a função retorna um valor nulo.
    """
    anos_numpy = np.asarray(anos, dtype=float)
    valores_numpy = np.asarray(valores, dtype=float)

    mascara_valida = np.isfinite(anos_numpy) & np.isfinite(valores_numpy)

    anos_validos = anos_numpy[mascara_valida]
    valores_validos = valores_numpy[mascara_valida]

    if len(anos_validos) < 2:
        return np.nan

    coeficiente_angular, intercepto = np.polyfit(
        anos_validos,
        valores_validos,
        1,
    )

    previsao = coeficiente_angular * ano_projecao + intercepto
    return float(previsao)


##Evita percentuais projetados menores que 0% ou maiores que 100%
def limitar_percentual(valor):
    if pd.isna(valor):
        return np.nan

    return float(np.clip(valor, 0.0, 1.0))


##Geração das projeções anuais em um novo CSV
def gerar_projecoes_2026(df, arquivo_projecoes, arquivo_log):
    """
    Consolida os indicadores por ano e gera oito KPIs projetados para 2026.

    O QlikView ficará responsável apenas por carregar e exibir os valores.
    """

    dados = df.copy()

    ##Ano utilizado como histórico para as projeções
    dados["ANO_BASE_PROJECAO"] = dados["DATA_ABERTURA"].dt.year

    dados = dados[
        dados["ANO_BASE_PROJECAO"].notna()
    ].copy()

    dados["ANO_BASE_PROJECAO"] = (
        dados["ANO_BASE_PROJECAO"]
        .astype(int)
    )

    ##Padronização dos status utilizados para identificar chamados fechados
    status_fechados = {
        "FECHADO",
        "ENCERRADO",
        "CONCLUIDO",
        "CONCLUÍDO",
        "RESOLVIDO",
        "FINALIZADO",
    }

    if "STATUS" in dados.columns:
        dados["STATUS_NORMALIZADO"] = (
            dados["STATUS"]
            .fillna("")
            .astype(str)
            .str.strip()
            .str.upper()
        )
    else:
        dados["STATUS_NORMALIZADO"] = ""

    dados["CHAMADO_FECHADO_PY"] = (
        dados["STATUS_NORMALIZADO"]
        .isin(status_fechados)
        .astype(int)
    )

    ##Cálculo do atendimento realizado dentro do SLA
    if "SLA_HORAS" in dados.columns:
        sla_horas = pd.to_numeric(
            dados["SLA_HORAS"],
            errors="coerce",
        )
    else:
        sla_horas = pd.Series(
            np.nan,
            index=dados.index,
            dtype="float64",
        )

    if "TEMPO_RESOLUCAO_HORAS" in dados.columns:
        tempo_resolucao = pd.to_numeric(
            dados["TEMPO_RESOLUCAO_HORAS"],
            errors="coerce",
        )
    else:
        tempo_resolucao = pd.Series(
            np.nan,
            index=dados.index,
            dtype="float64",
        )

    mascara_sla = (
        sla_horas.notna()
        & tempo_resolucao.notna()
    )

    dados["DENTRO_SLA_PY"] = np.where(
        mascara_sla,
        (tempo_resolucao <= sla_horas).astype(float),
        np.nan,
    )

    ##Campos numéricos usados nas projeções
    dados["PERCENTUAL_REDUCAO_TEMPO"] = pd.to_numeric(
        dados["PERCENTUAL_REDUCAO_TEMPO"],
        errors="coerce",
    )

    if "Custo Atividade To Be" in dados.columns:
        dados["CUSTO_PROJECAO_PY"] = pd.to_numeric(
            dados["Custo Atividade To Be"],
            errors="coerce",
        )
    else:
        dados["CUSTO_PROJECAO_PY"] = np.nan

    if "Qtd. Volumetria" in dados.columns:
        dados["VOLUMETRIA_PROJECAO_PY"] = pd.to_numeric(
            dados["Qtd. Volumetria"],
            errors="coerce",
        )
    else:
        dados["VOLUMETRIA_PROJECAO_PY"] = np.nan

    ##Agrupamento anual antes da aplicação da regressão
    indicadores_anuais = (
        dados
        .groupby(
            "ANO_BASE_PROJECAO",
            as_index=False,
        )
        .agg(
            TOTAL_CHAMADOS=(
                "ID_CHAMADO",
                "count",
            ),
            CHAMADOS_FECHADOS=(
                "CHAMADO_FECHADO_PY",
                "sum",
            ),
            ANALISTAS_ATIVOS=(
                "ANALISTA",
                "nunique",
            ),
            PERCENTUAL_DENTRO_SLA=(
                "DENTRO_SLA_PY",
                "mean",
            ),
            PERCENTUAL_REDUCAO_TEMPO=(
                "PERCENTUAL_REDUCAO_TEMPO",
                "median",
            ),
            CUSTO_MEDIO=(
                "CUSTO_PROJECAO_PY",
                "mean",
            ),
            VOLUMETRIA_MEDIANA=(
                "VOLUMETRIA_PROJECAO_PY",
                "median",
            ),
        )
        .sort_values("ANO_BASE_PROJECAO")
        .reset_index(drop=True)
    )

    ##Performance anual por analista em fechamento de chamados
    indicadores_anuais["FECHADOS_POR_ANALISTA"] = np.where(
        indicadores_anuais["ANALISTAS_ATIVOS"] > 0,
        (
            indicadores_anuais["CHAMADOS_FECHADOS"]
            / indicadores_anuais["ANALISTAS_ATIVOS"]
        ),
        np.nan,
    )

    anos = indicadores_anuais[
        "ANO_BASE_PROJECAO"
    ].to_numpy(dtype=float)

    ##As oito projeções calculadas pelo NumPy
    proj_total_chamados = projetar_com_numpy(
        anos,
        indicadores_anuais["TOTAL_CHAMADOS"],
    )

    proj_chamados_fechados = projetar_com_numpy(
        anos,
        indicadores_anuais["CHAMADOS_FECHADOS"],
    )

    proj_fechados_por_analista = projetar_com_numpy(
        anos,
        indicadores_anuais["FECHADOS_POR_ANALISTA"],
    )

    proj_sla_dentro_pct = limitar_percentual(
        projetar_com_numpy(
            anos,
            indicadores_anuais["PERCENTUAL_DENTRO_SLA"],
        )
    )

    proj_reducao_tempo_pct = limitar_percentual(
        projetar_com_numpy(
            anos,
            indicadores_anuais["PERCENTUAL_REDUCAO_TEMPO"],
        )
    )

    proj_custo_medio = projetar_com_numpy(
        anos,
        indicadores_anuais["CUSTO_MEDIO"],
    )

    proj_volumetria_mediana = projetar_com_numpy(
        anos,
        indicadores_anuais["VOLUMETRIA_MEDIANA"],
    )

    ##Não permite resultados negativos para indicadores operacionais
    if pd.notna(proj_total_chamados):
        proj_total_chamados = max(
            proj_total_chamados,
            0,
        )

    if pd.notna(proj_chamados_fechados):
        proj_chamados_fechados = max(
            proj_chamados_fechados,
            0,
        )

    if pd.notna(proj_fechados_por_analista):
        proj_fechados_por_analista = max(
            proj_fechados_por_analista,
            0,
        )

    if pd.notna(proj_custo_medio):
        proj_custo_medio = max(
            proj_custo_medio,
            0,
        )

    if pd.notna(proj_volumetria_mediana):
        proj_volumetria_mediana = max(
            proj_volumetria_mediana,
            0,
        )

    ##Crescimento da projeção comparado ao último ano disponível
    ultimo_ano_base = int(
        indicadores_anuais["ANO_BASE_PROJECAO"].max()
    )

    total_ultimo_ano = float(
        indicadores_anuais.loc[
            indicadores_anuais["ANO_BASE_PROJECAO"]
            == ultimo_ano_base,
            "TOTAL_CHAMADOS",
        ].iloc[0]
    )

    if (
        total_ultimo_ano > 0
        and pd.notna(proj_total_chamados)
    ):
        proj_crescimento_chamados_pct = (
            proj_total_chamados
            / total_ultimo_ano
        ) - 1
    else:
        proj_crescimento_chamados_pct = np.nan

    ##Nova tabela de projeções identificada pela chave fixa 2026PY
    ##Regressão feita, obg yt
    projecoes = pd.DataFrame(
        [
            {
                "KeyPy": "2026PY",
                "ANO_PROJECAO": 2026,
                "ULTIMO_ANO_BASE": ultimo_ano_base,
                "METODO_PROJECAO": "REGRESSAO_LINEAR_NUMPY",
                "PROJ_TOTAL_CHAMADOS": (
                    round(proj_total_chamados)
                    if pd.notna(proj_total_chamados)
                    else pd.NA
                ),
                "PROJ_CRESCIMENTO_CHAMADOS_PCT": (
                    round(
                        proj_crescimento_chamados_pct,
                        6,
                    )
                    if pd.notna(
                        proj_crescimento_chamados_pct
                    )
                    else pd.NA
                ),
                "PROJ_CHAMADOS_FECHADOS": (
                    round(proj_chamados_fechados)
                    if pd.notna(proj_chamados_fechados)
                    else pd.NA
                ),
                "PROJ_FECHADOS_POR_ANALISTA": (
                    round(
                        proj_fechados_por_analista,
                        2,
                    )
                    if pd.notna(
                        proj_fechados_por_analista
                    )
                    else pd.NA
                ),
                "PROJ_SLA_DENTRO_PCT": (
                    round(
                        proj_sla_dentro_pct,
                        6,
                    )
                    if pd.notna(proj_sla_dentro_pct)
                    else pd.NA
                ),
                "PROJ_REDUCAO_TEMPO_PCT": (
                    round(
                        proj_reducao_tempo_pct,
                        6,
                    )
                    if pd.notna(
                        proj_reducao_tempo_pct
                    )
                    else pd.NA
                ),
                "PROJ_CUSTO_MEDIO": (
                    round(proj_custo_medio, 2)
                    if pd.notna(proj_custo_medio)
                    else pd.NA
                ),
                "PROJ_VOLUMETRIA_MEDIANA": (
                    round(
                        proj_volumetria_mediana,
                        2,
                    )
                    if pd.notna(
                        proj_volumetria_mediana
                    )
                    else pd.NA
                ),
            }
        ]
    )

    projecoes.to_csv(
        arquivo_projecoes,
        sep=";",
        decimal=",",
        encoding="utf-8-sig",
        index=False,
    )

    registrar_log(
        f"Arquivo de projeções gerado: {arquivo_projecoes}",
        arquivo_log,
    )

    registrar_log(
        (
            "Projeção 2026 - Total de chamados: "
            f"{projecoes['PROJ_TOTAL_CHAMADOS'].iloc[0]}"
        ),
        arquivo_log,
    )

    return projecoes, indicadores_anuais


##Inicio da aplicação (Ou pipeline)
def executar_pipeline() -> None:
    with open(CONFIG_PATH, "r", encoding="utf-8") as arquivo_config:
        config = json.load(arquivo_config)

    arquivo_excel = config["arquivo_excel"]
    aba_excel = config["aba_excel"]
    arquivo_fato = config["arquivo_fato"]
    arquivo_dim_abertura = config["arquivo_dim_abertura"]
    arquivo_dim_fechamento = config["arquivo_dim_fechamento"]
    arquivo_log = config["arquivo_log"]

    ##Novo arquivo CSV que receberá as projeções feitas pelo Python
    arquivo_projecoes = config.get(
        "arquivo_projecoes",
        r"C:\CSN\Projecoes.csv",
    )

##Path declarado
    Path(arquivo_fato).parent.mkdir(parents=True, exist_ok=True)
    Path(arquivo_dim_abertura).parent.mkdir(parents=True, exist_ok=True)
    Path(arquivo_dim_fechamento).parent.mkdir(parents=True, exist_ok=True)
    Path(arquivo_log).parent.mkdir(parents=True, exist_ok=True)
    Path(arquivo_projecoes).parent.mkdir(parents=True, exist_ok=True)
#Ajustei o print
    print("=" * 60)
    print("Executando pipeline...")
    print("=" * 60)

    registrar_log("Iniciando pipeline CSN.", arquivo_log)
##Pandas funcionou melhor q Pyspark...
    df = pd.read_excel(arquivo_excel, sheet_name=aba_excel)
    registros_lidos = len(df)

    df = df.dropna(how="all").reset_index(drop=True)
    df = df.head(3000).copy()
    registros_apos_remover_vazios = len(df)
##Data Frame.
    df.columns = [
        re.sub(r"\s+", " ", str(col)).strip().replace('"', "")
        for col in df.columns
    ]
##No final ficou essas
    colunas_int = [
        "ID_CHAMADO",
        "SLA_HORAS",
        "TEMPO_RESOLUCAO_HORAS",
        "SATISFACAO_CLIENTE",
    ]
##Erro formatação, ajuste no df por conta da volumetria com aquelas funções excel
    for coluna in colunas_int:
        if coluna in df.columns:
            df[coluna] = pd.to_numeric(df[coluna], errors="coerce").astype("Int64")

    if "Qtd. Volumetria" in df.columns:
        df["Qtd. Volumetria"] = (
            pd.to_numeric(df["Qtd. Volumetria"], errors="coerce")
            .round(0)
            .astype("Int64")
        )

    colunas_texto = df.select_dtypes(include=["object", "string"]).columns

    for coluna in colunas_texto:
        df[coluna] = df[coluna].apply(limpar_texto_geral)
##Ajustando os dados tirando case sensitive
    if "CADEIA" in df.columns:
        df["CADEIA"] = df["CADEIA"].apply(limpar_cadeia)

    if "ID_CHAMADO" in df.columns:
        qtd_ids_duplicados = int(df.duplicated(subset=["ID_CHAMADO"], keep=False).sum())
    else:
        qtd_ids_duplicados = 0
##Ajuste de calendario
    df["DATA_ABERTURA"] = pd.to_datetime(df["DATA_ABERTURA"], errors="coerce")
    df["DATA_FECHAMENTO"] = pd.to_datetime(df["DATA_FECHAMENTO"], errors="coerce")
##Relacionamento para o qlik não pegar chave sintetica
    df["DataAberturaKey"] = df["DATA_ABERTURA"].dt.strftime("%Y%m%d")
    df["DataFechamentoKey"] = df["DATA_FECHAMENTO"].dt.strftime("%Y%m%d")

    df["HORA_ABERTURA"] = df["DATA_ABERTURA"].dt.strftime("%H:%M:%S")
    df["HORA_FECHAMENTO"] = df["DATA_FECHAMENTO"].dt.strftime("%H:%M:%S")

    col_as_is = "Tempo Atividade AS IS"
    col_to_be = "Tempo Atividade TO BE"
##Conversão de tempo, mas tem poucos dados
    if col_as_is in df.columns:
        df["TEMPO_AS_IS_MINUTOS"] = df[col_as_is].apply(converter_tempo_para_minutos)
    else:
        df["TEMPO_AS_IS_MINUTOS"] = pd.NA

    if col_to_be in df.columns:
        df["TEMPO_TO_BE_MINUTOS"] = df[col_to_be].apply(converter_tempo_para_minutos)
    else:
        df["TEMPO_TO_BE_MINUTOS"] = pd.NA

    df["TEMPO_ECONOMIZADO_MINUTOS"] = (
        df["TEMPO_AS_IS_MINUTOS"] - df["TEMPO_TO_BE_MINUTOS"]
    )

    df["PERCENTUAL_REDUCAO_TEMPO"] = pd.NA

    mascara_as_is_valido = (
        df["TEMPO_AS_IS_MINUTOS"].notna()
        & df["TEMPO_TO_BE_MINUTOS"].notna()
        & (df["TEMPO_AS_IS_MINUTOS"] != 0)
    )
##Mais erro de divisão por 0, ajuste
    df.loc[mascara_as_is_valido, "PERCENTUAL_REDUCAO_TEMPO"] = (
        df.loc[mascara_as_is_valido, "TEMPO_ECONOMIZADO_MINUTOS"]
        / df.loc[mascara_as_is_valido, "TEMPO_AS_IS_MINUTOS"]
    )

    df["POSSUI_DADOS_AUTOMACAO"] = df["TEMPO_AS_IS_MINUTOS"].notna().map(
        {True: "SIM", False: "NAO"}
    )

##Nova chave fixa usada para relacionar a Fato com Projecoes.csv no Qlik
    df["KeyPy"] = "2026PY"

##Criando CSV
    dim_abertura = criar_dim_calendario(
        df,
        coluna_data="DATA_ABERTURA",
        nome_chave="DataAberturaKey",
        prefixo="ABERTURA",
    )

    dim_fechamento = criar_dim_calendario(
        df,
        coluna_data="DATA_FECHAMENTO",
        nome_chave="DataFechamentoKey",
        prefixo="FECHAMENTO",
    )

    ##As projeções são criadas antes da remoção das datas do DataFrame
    projecoes, indicadores_anuais = gerar_projecoes_2026(
        df,
        arquivo_projecoes,
        arquivo_log,
    )

    fato = df.drop(
        columns=[
            "DATA_ABERTURA",
            "DATA_FECHAMENTO",
            "Tempo Atividade AS IS",
            "Tempo Atividade TO BE",
        ],
        errors="ignore",
    )

    fato.to_csv(
        arquivo_fato,
        sep=";",
        decimal=",",
        encoding="utf-8-sig",
        index=False,
    )

    dim_abertura.to_csv(
        arquivo_dim_abertura,
        sep=";",
        decimal=",",
        encoding="utf-8-sig",
        index=False,
    )

    dim_fechamento.to_csv(
        arquivo_dim_fechamento,
        sep=";",
        decimal=",",
        encoding="utf-8-sig",
        index=False,
    )
##Logs, adicionei mais, estavam poucos
    registrar_log(f"Registros lidos: {registros_lidos}", arquivo_log)
    registrar_log(f"Registros processados: {registros_apos_remover_vazios}", arquivo_log)
    registrar_log(f"IDs duplicados encontrados: {qtd_ids_duplicados}", arquivo_log)
    registrar_log(f"Fato gerada: {arquivo_fato}", arquivo_log)
    registrar_log(f"Dimensão abertura gerada: {arquivo_dim_abertura}", arquivo_log)
    registrar_log(f"Dimensão fechamento gerada: {arquivo_dim_fechamento}", arquivo_log)
    registrar_log(f"Projeções geradas: {arquivo_projecoes}", arquivo_log)
    registrar_log(
        f"Anos históricos usados na projeção: {len(indicadores_anuais)}",
        arquivo_log,
    )
    registrar_log("Pipeline finalizada com sucesso.", arquivo_log)

    print("Pipeline executada com sucesso.")
    print(f"Projeções geradas em: {arquivo_projecoes}")
    print("=" * 60)

##Aqui devo chamar a aplicação!
if __name__ == "__main__":
    with open(CONFIG_PATH, "r", encoding="utf-8") as arquivo_config:
        config_inicial = json.load(arquivo_config)

    intervalo_segundos = int(config_inicial.get("intervalo_segundos", 300))
    arquivo_log_inicial = config_inicial.get("arquivo_log", r"C:\CSN\pipeline_log.txt")

    while True:
        try:
            executar_pipeline()
        except Exception as erro:
            print(f"ERRO NA PIPELINE: {erro}")
            registrar_log(f"ERRO NA PIPELINE: {erro}", arquivo_log_inicial)

        time.sleep(intervalo_segundos)