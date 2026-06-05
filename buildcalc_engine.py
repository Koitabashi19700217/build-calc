"""
BuildCalc & FIXX — 計算エンジン
土地・建築費・住宅ローン統合シミュレーター
"""

from dataclasses import dataclass, field
from typing import Literal


# ── 定数 ──────────────────────────────────────────────────────────────

# 建築単価テーブル（万円/坪）全国標準 ※2026年実勢ベース
UNIT_TABLE = {
    "kodate": {
        "木造": {"min": 70, "mid": 85, "max": 110},
        "鉄骨": {"min": 85, "mid": 100, "max": 125},
        "RC":   {"min": 100, "mid": 120, "max": 150},
    },
    "apart": {
        "木造": {"min": 75, "mid": 90, "max": 110},
        "鉄骨": {"min": 90, "mid": 108, "max": 130},
        "RC":   {"min": 110, "mid": 130, "max": 160},
    },
}

# 都道府県別地域補正係数（全国標準 = 1.00）
PREF_CORRECTION = {
    "北海道": 1.02, "青森": 0.97, "岩手": 0.97, "宮城": 1.02,
    "秋田": 0.96, "山形": 0.96, "福島": 0.98, "茨城": 0.99,
    "栃木": 0.99, "群馬": 0.99, "埼玉": 1.05, "千葉": 1.04,
    "東京": 1.12, "神奈川": 1.08, "新潟": 0.98, "富山": 0.97,
    "石川": 0.98, "福井": 0.97, "山梨": 0.98, "長野": 0.98,
    "岐阜": 0.99, "静岡": 1.01, "愛知": 1.05, "三重": 1.00,
    "滋賀": 1.00, "京都": 1.06, "大阪": 1.08, "兵庫": 1.05,
    "奈良": 1.02, "和歌山": 1.00, "鳥取": 0.96, "島根": 0.96,
    "岡山": 1.00, "広島": 1.02, "山口": 0.99, "徳島": 0.97,
    "香川": 0.98, "愛媛": 0.98, "高知": 0.97, "福岡": 1.03,
    "佐賀": 0.97, "長崎": 0.98, "熊本": 0.99, "大分": 0.98,
    "宮崎": 0.97, "鹿児島": 0.98, "沖縄": 1.04,
}

# 外構グレード別単価（万円/㎡）
GAIKO_TABLE = {
    "シンプル":       {"unit": 1.5, "note": "必要最低限・駐車場＋境界"},
    "スタンダード":   {"unit": 2.5, "note": "カーポート・アプローチ・フェンス"},
    "ハイグレード":   {"unit": 4.0, "note": "タイル・植栽・門扉・宅配BOX"},
}

# 首都圏外構補正（神奈川・東京・埼玉・千葉）
GAIKO_METRO_PREFS = {"神奈川", "東京", "埼玉", "千葉"}
GAIKO_METRO_CORRECTION = 1.12


# ── データクラス ────────────────────────────────────────────────────

@dataclass
class SiteInput:
    """物件・エリア入力"""
    pref: str = "神奈川"
    area_sqm: float = 165.0       # 土地面積（㎡）
    land_price: float = 3800.0    # 土地価格（万円）
    bcr: float = 60.0             # 建ぺい率（%）
    far: float = 150.0            # 容積率（%）
    floors: int = 2               # 階数


@dataclass
class BuildInput:
    """建築条件入力"""
    use: Literal["kodate", "apart"] = "kodate"
    structure: Literal["木造", "鉄骨", "RC"] = "木造"
    grade: Literal["min", "mid", "max"] = "mid"
    tsubo_price: float = 65.0     # 建築単価（万円/坪）※補正前
    gaiko_grade: str = "スタンダード"
    gaiko_manual: float | None = None  # 手動入力時はこちら優先


@dataclass
class LoanInput:
    """ローン条件入力"""
    down: float = 500.0           # 頭金（万円）
    annual_rate: float = 1.8      # 金利（年率%）
    years: int = 25               # 返済期間（年）


@dataclass
class InvestInput:
    """投資・建売用追加入力"""
    annual_rent: float = 0.0      # 年間賃料収入（万円）
    vacancy_rate: float = 10.0    # 空室率（%）
    exit_price: float = 0.0       # 出口想定価格（万円）


@dataclass
class ResidenceInput:
    """居住用追加入力"""
    household_income: float = 700.0   # 世帯年収（万円）
    target_burden_ratio: float = 25.0  # 返済負担率目標（%）


@dataclass
class CostResult:
    """事業費内訳"""
    land_price: float
    build_cost: float             # 建築費（地域補正済）
    gaiko_cost: float             # 外構費用
    total_cost: float             # 総事業費
    floor_area_sqm: float         # 延床面積（㎡）
    floor_area_tsubo: float       # 延床面積（坪）
    build_area_sqm: float         # 建築面積（㎡）
    adjusted_tsubo_price: float   # 地域補正後坪単価
    land_pct: float
    build_pct: float
    gaiko_pct: float


@dataclass
class LoanResult:
    """ローン計算結果"""
    loan_amount: float            # 借入額（万円）
    monthly_payment: float        # 月返済額（万円）
    annual_payment: float         # 年返済額（万円）
    total_payment: float          # 総返済額（万円）


@dataclass
class InvestResult:
    """投資チェック結果"""
    yield_rate: float             # 表面利回り（%）
    effective_rent: float         # 実効賃料（万円/年）
    dscr: float                   # DSCR
    burden_ratio: float           # 返済負担率（賃料ベース%）
    profit: float                 # 出口利益（万円）
    profit_rate: float            # 利益率（%）
    yield_judge: str              # OK / 注意 / 低利回り / —
    dscr_judge: str
    burden_judge: str
    profit_judge: str


@dataclass
class ResidenceResult:
    """居住用チェック結果"""
    actual_burden_ratio: float    # 実際の返済負担率（%）
    max_loan_by_income: float     # 年収ベース借入可能額（万円）
    monthly_target: float         # 目標月返済額（万円）
    surplus_or_deficit: float     # 余裕額（＋）or 不足額（－）（万円）
    burden_judge: str             # OK / やや超過 / 超過
    budget_judge: str             # 予算内 / 予算オーバー


# ── コア計算関数 ─────────────────────────────────────────────────────

def pmt(annual_rate_pct: float, years: int, loan_man: float) -> float:
    """
    元利均等返済の月返済額を返す（万円）
    annual_rate_pct: 年利（%）
    years: 返済期間（年）
    loan_man: 借入額（万円）
    """
    r = annual_rate_pct / 100 / 12
    n = years * 12
    pv = loan_man * 10000
    if r == 0:
        monthly = pv / n
    else:
        monthly = pv * r * (1 + r) ** n / ((1 + r) ** n - 1)
    return monthly / 10000  # 万円に戻す


def calc_floor_area(site: SiteInput) -> tuple[float, float, float]:
    """
    建築面積・延床面積・坪換算を返す
    Returns: (build_area_sqm, floor_area_sqm, floor_area_tsubo)
    """
    build_area = site.area_sqm * (site.bcr / 100)
    floor_area = min(site.area_sqm * (site.far / 100), build_area * site.floors)
    tsubo = floor_area / 3.3058
    return build_area, floor_area, tsubo


def calc_build_cost(site: SiteInput, build: BuildInput) -> tuple[float, float]:
    """
    建築費（地域補正済）と補正後坪単価を返す（万円）
    Returns: (build_cost, adjusted_tsubo_price)
    """
    correction = PREF_CORRECTION.get(site.pref, 1.00)
    adjusted = build.tsubo_price * correction
    _, _, tsubo = calc_floor_area(site)
    cost = round(tsubo * adjusted)
    return cost, adjusted


def calc_gaiko_cost(site: SiteInput, build: BuildInput) -> float:
    """
    外構費用を返す（万円）
    手動入力があればそちら優先、なければグレード×面積で自動計算
    """
    if build.gaiko_manual is not None:
        return build.gaiko_manual
    unit = GAIKO_TABLE[build.gaiko_grade]["unit"]
    metro_corr = GAIKO_METRO_CORRECTION if site.pref in GAIKO_METRO_PREFS else 1.00
    return round(site.area_sqm * unit * metro_corr)


def calc_cost(site: SiteInput, build: BuildInput) -> CostResult:
    """事業費内訳を計算"""
    build_area, floor_area, tsubo = calc_floor_area(site)
    build_cost, adj_tsubo = calc_build_cost(site, build)
    gaiko_cost = calc_gaiko_cost(site, build)
    total = site.land_price + build_cost + gaiko_cost

    land_pct  = round(site.land_price / total * 100, 1) if total > 0 else 0
    build_pct = round(build_cost / total * 100, 1) if total > 0 else 0
    gaiko_pct = round(100 - land_pct - build_pct, 1)

    return CostResult(
        land_price=site.land_price,
        build_cost=build_cost,
        gaiko_cost=gaiko_cost,
        total_cost=total,
        floor_area_sqm=round(floor_area, 1),
        floor_area_tsubo=round(tsubo, 1),
        build_area_sqm=round(build_area, 1),
        adjusted_tsubo_price=round(adj_tsubo, 1),
        land_pct=land_pct,
        build_pct=build_pct,
        gaiko_pct=gaiko_pct,
    )


def calc_loan(cost: CostResult, loan_input: LoanInput) -> LoanResult:
    """ローン計算"""
    loan_amount = max(cost.total_cost - loan_input.down, 0)
    monthly = pmt(loan_input.annual_rate, loan_input.years, loan_amount)
    annual = monthly * 12
    total = annual * loan_input.years
    return LoanResult(
        loan_amount=round(loan_amount),
        monthly_payment=round(monthly, 1),
        annual_payment=round(annual, 1),
        total_payment=round(total),
    )


def calc_invest(
    cost: CostResult,
    loan: LoanResult,
    inv: InvestInput,
) -> InvestResult:
    """投資・建売チェック"""
    effective_rent = inv.annual_rent * (1 - inv.vacancy_rate / 100)
    yield_rate = (effective_rent / cost.total_cost * 100) if cost.total_cost > 0 else 0
    dscr = (effective_rent / loan.annual_payment) if loan.annual_payment > 0 and effective_rent > 0 else 0
    burden = (loan.annual_payment / effective_rent * 100) if effective_rent > 0 else 0
    profit = inv.exit_price - cost.total_cost
    profit_rate = (profit / cost.total_cost * 100) if cost.total_cost > 0 else 0

    yield_judge = (
        "OK" if yield_rate >= 5 else
        "注意" if yield_rate >= 3.5 else
        "低利回り" if yield_rate > 0 else "—"
    )
    dscr_judge = (
        "OK" if dscr >= 1.3 else
        "注意" if dscr >= 1.0 else
        "NG" if dscr > 0 else "—"
    )
    burden_judge = (
        "OK" if 0 < burden <= 70 else
        "注意" if burden <= 90 else
        "NG" if burden > 0 else "—"
    )
    profit_judge = (
        f"+{round(profit)}万円" if profit > 0 and inv.exit_price > 0 else
        f"{round(profit)}万円" if inv.exit_price > 0 else "—"
    )

    return InvestResult(
        yield_rate=round(yield_rate, 1),
        effective_rent=round(effective_rent, 1),
        dscr=round(dscr, 2),
        burden_ratio=round(burden, 1),
        profit=round(profit),
        profit_rate=round(profit_rate, 1),
        yield_judge=yield_judge,
        dscr_judge=dscr_judge,
        burden_judge=burden_judge,
        profit_judge=profit_judge,
    )


def calc_residence(
    cost: CostResult,
    loan: LoanResult,
    loan_input: LoanInput,
    res: ResidenceInput,
) -> ResidenceResult:
    """居住用チェック"""
    actual_ratio = (loan.annual_payment / res.household_income * 100) if res.household_income > 0 else 0
    monthly_target = res.household_income * (res.target_burden_ratio / 100) / 12
    max_loan = _max_loan_from_monthly(monthly_target, loan_input.annual_rate, loan_input.years)
    surplus = max_loan - loan.loan_amount

    burden_judge = (
        "OK" if actual_ratio <= res.target_burden_ratio else
        "やや超過" if actual_ratio <= 30 else "超過"
    )
    budget_judge = "予算内" if surplus >= 0 else "予算オーバー"

    return ResidenceResult(
        actual_burden_ratio=round(actual_ratio, 1),
        max_loan_by_income=round(max_loan),
        monthly_target=round(monthly_target, 1),
        surplus_or_deficit=round(surplus),
        burden_judge=burden_judge,
        budget_judge=budget_judge,
    )


def _max_loan_from_monthly(monthly_man: float, annual_rate_pct: float, years: int) -> float:
    """目標月返済額から逆算した最大借入額（万円）"""
    r = annual_rate_pct / 100 / 12
    n = years * 12
    if r == 0:
        return monthly_man * n
    factor = r * (1 + r) ** n / ((1 + r) ** n - 1)
    return monthly_man / factor if factor > 0 else 0


def get_default_tsubo(use: str, structure: str, grade: str) -> float:
    """用途・構造・グレードから推奨坪単価を返す"""
    return UNIT_TABLE.get(use, UNIT_TABLE["kodate"]).get(structure, {}).get(grade, 65.0)


def get_tsubo_range(use: str, structure: str) -> tuple[float, float]:
    """用途・構造から坪単価レンジ（min, max）を返す"""
    t = UNIT_TABLE.get(use, UNIT_TABLE["kodate"]).get(structure, {})
    return t.get("min", 55), t.get("max", 85)


# ── 一括計算（メイン入口）───────────────────────────────────────────

def run_all(
    site: SiteInput,
    build: BuildInput,
    loan_input: LoanInput,
    inv: InvestInput | None = None,
    res: ResidenceInput | None = None,
) -> dict:
    """
    全計算を一括実行して辞書で返す
    inv または res のどちらかを渡す（両方も可）
    """
    cost = calc_cost(site, build)
    loan = calc_loan(cost, loan_input)

    result = {"cost": cost, "loan": loan}

    if inv is not None:
        result["invest"] = calc_invest(cost, loan, inv)

    if res is not None:
        result["residence"] = calc_residence(cost, loan, loan_input, res)

    return result


# ── 動作確認 ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    site = SiteInput(pref="神奈川", area_sqm=165, land_price=3800, bcr=60, far=150, floors=2)
    build = BuildInput(use="kodate", structure="木造", grade="mid", tsubo_price=65)
    loan_input = LoanInput(down=500, annual_rate=1.8, years=25)
    inv = InvestInput(annual_rent=240, vacancy_rate=10, exit_price=5800)
    res = ResidenceInput(household_income=700, target_burden_ratio=25)

    r = run_all(site, build, loan_input, inv, res)

    c = r["cost"]
    l = r["loan"]
    i = r["invest"]
    rv = r["residence"]

    print("=== 事業費内訳 ===")
    print(f"  土地      : {c.land_price:,}万円 ({c.land_pct}%)")
    print(f"  建築費    : {c.build_cost:,}万円 ({c.build_pct}%) / {c.adjusted_tsubo_price}万/坪")
    print(f"  外構      : {c.gaiko_cost:,}万円 ({c.gaiko_pct}%)")
    print(f"  総事業費  : {c.total_cost:,}万円")
    print(f"  延床面積  : {c.floor_area_sqm}㎡ ({c.floor_area_tsubo}坪)")

    print("\n=== ローン ===")
    print(f"  借入額    : {l.loan_amount:,}万円")
    print(f"  月返済    : {l.monthly_payment}万円")
    print(f"  年返済    : {l.annual_payment}万円")
    print(f"  総返済    : {l.total_payment:,}万円")

    print("\n=== 投資チェック ===")
    print(f"  表面利回り: {i.yield_rate}% [{i.yield_judge}]")
    print(f"  DSCR      : {i.dscr} [{i.dscr_judge}]")
    print(f"  返済負担率: {i.burden_ratio}% [{i.burden_judge}]")
    print(f"  出口利益  : {i.profit_judge}")

    print("\n=== 居住用チェック ===")
    print(f"  返済負担率: {rv.actual_burden_ratio}% [{rv.burden_judge}]")
    print(f"  借入可能額: {rv.max_loan_by_income:,}万円 [{rv.budget_judge}]")
    print(f"  余裕/不足 : {rv.surplus_or_deficit:+,}万円")
