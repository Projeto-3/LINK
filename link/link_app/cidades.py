"""Coordenadas aproximadas de cidades, para posicionar projetos no mapa sem depender de API externa."""
import unicodedata


def _norm(texto):
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return " ".join(sem_acento.lower().split())


_CIDADES = {
    # Grande Recife e Pernambuco
    "Recife": (-8.0578, -34.8829), "Olinda": (-8.0089, -34.8553),
    "Jaboatão dos Guararapes": (-8.1130, -35.0149), "Paulista": (-7.9407, -34.8728),
    "Camaragibe": (-8.0210, -34.9780), "São Lourenço da Mata": (-8.0023, -35.0178),
    "Cabo de Santo Agostinho": (-8.2864, -35.0346), "Abreu e Lima": (-7.9006, -34.9007),
    "Igarassu": (-7.8340, -34.9068), "Ipojuca": (-8.3994, -35.0617), "Moreno": (-8.1190, -35.0910),
    "Caruaru": (-8.2760, -35.9760), "Petrolina": (-9.3891, -40.5030), "Garanhuns": (-8.8903, -36.4930),
    "Vitória de Santo Antão": (-8.1180, -35.2920), "Gravatá": (-8.2010, -35.5650),
    "Goiana": (-7.5600, -35.0020), "Serra Talhada": (-7.9860, -38.2980),
    "Porto de Galinhas": (-8.5050, -35.0050), "Fernando de Noronha": (-3.8540, -32.4240),
    # Capitais
    "Rio Branco": (-9.9754, -67.8249), "Maceió": (-9.6658, -35.7353), "Macapá": (0.0349, -51.0694),
    "Manaus": (-3.1190, -60.0217), "Salvador": (-12.9714, -38.5014), "Fortaleza": (-3.7319, -38.5267),
    "Brasília": (-15.7939, -47.8828), "Vitória": (-20.3155, -40.3128), "Goiânia": (-16.6869, -49.2648),
    "São Luís": (-2.5307, -44.3068), "Cuiabá": (-15.6014, -56.0979), "Campo Grande": (-20.4697, -54.6201),
    "Belo Horizonte": (-19.9167, -43.9345), "Belém": (-1.4558, -48.4902), "João Pessoa": (-7.1195, -34.8450),
    "Curitiba": (-25.4284, -49.2733), "Teresina": (-5.0892, -42.8019), "Rio de Janeiro": (-22.9068, -43.1729),
    "Natal": (-5.7945, -35.2110), "Porto Alegre": (-30.0346, -51.2177), "Porto Velho": (-8.7612, -63.9004),
    "Boa Vista": (2.8235, -60.6758), "Florianópolis": (-27.5954, -48.5480), "São Paulo": (-23.5505, -46.6333),
    "Aracaju": (-10.9472, -37.0731), "Palmas": (-10.1689, -48.3317),
    # Outras cidades grandes
    "Campinas": (-22.9099, -47.0626), "Santos": (-23.9608, -46.3336), "Niterói": (-22.8832, -43.1034),
    "Londrina": (-23.3045, -51.1696), "Joinville": (-26.3045, -48.8487), "Uberlândia": (-18.9186, -48.2772),
    "Feira de Santana": (-12.2664, -38.9663), "Campina Grande": (-7.2307, -35.8811),
    "Juazeiro do Norte": (-7.2130, -39.3153), "Ribeirão Preto": (-21.1775, -47.8103),
}

COORDENADAS = {_norm(nome): coord for nome, coord in _CIDADES.items()}


def coordenadas(cidade):
    """Devolve (lat, lng) da cidade ou None se não estiver na tabela."""
    return COORDENADAS.get(_norm(cidade))
