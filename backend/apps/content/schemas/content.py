from ninja import Schema


class ScenarioOut(Schema):
    n: int
    title: str


class SlotOut(Schema):
    id: int
    game: str
    name: str
    focus: str
    tiers: list[int]
    auto: bool
    ready: bool


class ClusterOut(Schema):
    id: str
    level: str
    title: str
    blocks: list[str]
    scenarios: list[ScenarioOut]
    word_count: int
    slots: list[SlotOut]


class WordOut(Schema):
    id: str
    cluster_id: str
    es: str
    de: list[str]
    wt: str
    gender: str
    kind: str
    scen: list[int]
    ex_es: str
    ex_de: str
    ff: str
    mn: str
    emoji: str
