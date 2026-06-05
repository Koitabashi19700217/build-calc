"""
BuildCalc & FIXX — Streamlit UI
実行: streamlit run buildcalc_app.py
"""

import streamlit as st
from buildcalc_engine import (
    SiteInput, BuildInput, LoanInput, InvestInput, ResidenceInput,
    run_all, get_default_tsubo, get_tsubo_range,
    PREF_CORRECTION, UNIT_TABLE, GAIKO_TABLE,
)

st.set_page_config(
    page_title="BuildCalc & FIXX",
    page_icon="🏗️",
    layout="wide",
)

# ── スタイル ──────────────────────────────────────────────────────────
st.markdown("""
<style>
.badge-ok   { background:#EAF3DE; color:#3B6D11; padding:2px 10px; border-radius:20px; font-size:12px; font-weight:600; }
.badge-warn { background:#FAEEDA; color:#854F0B; padding:2px 10px; border-radius:20px; font-size:12px; font-weight:600; }
.badge-ng   { background:#FCEBEB; color:#A32D2D; padding:2px 10px; border-radius:20px; font-size:12px; font-weight:600; }
.metric-label { font-size:12px; color:#888; margin-bottom:2px; }
.section-title { font-size:13px; font-weight:600; color:#888; text-transform:uppercase; letter-spacing:.05em; margin-bottom:8px; }
.cost-detail { font-size:12px; color:#888; line-height:2; }
</style>
""", unsafe_allow_html=True)


def badge(judge: str) -> str:
    cls = (
        "badge-ok" if judge in ("OK", "適合", "予算内") else
        "badge-warn" if judge in ("注意", "やや超過", "要確認") else
        "badge-ng"
    )
    return f'<span class="{cls}">{judge}</span>'


# ── サイドバー：モード切替 ────────────────────────────────────────────
with st.sidebar:
    st.markdown("### BuildCalc & FIXX")
    mode = st.radio("モード", ["社内チェック用", "クライアント提示用"], index=0)
    st.divider()
    st.caption("社内用：全項目表示\nクライアント用：主要指標のみ")

is_client = (mode == "クライアント提示用")

# ── タブ ─────────────────────────────────────────────────────────────
tab_inv, tab_res = st.tabs(["🏢 投資・建売", "🏠 居住用（マイホーム）"])


# ════════════════════════════════════════════════════════════════════
# 共通入力ブロック（両タブで使う関数）
# ════════════════════════════════════════════════════════════════════

def input_site(key: str) -> SiteInput:
    st.markdown('<div class="section-title">物件・エリア</div>', unsafe_allow_html=True)
    prefs = list(PREF_CORRECTION.keys())
    col1, col2, col3 = st.columns(3)
    with col1:
        pref = st.selectbox("都道府県", prefs,
                            index=prefs.index("神奈川"), key=f"pref_{key}")
    with col2:
        area = st.number_input("土地面積（㎡）", value=165.0, min_value=10.0, key=f"area_{key}")
    with col3:
        land = st.number_input("土地価格（万円）", value=3800, min_value=0, key=f"land_{key}")

    col4, col5, col6 = st.columns(3)
    with col4:
        bcr = st.number_input("建ぺい率（%）", value=60.0, min_value=10.0, max_value=80.0, key=f"bcr_{key}")
    with col5:
        far = st.number_input("容積率（%）", value=150.0, min_value=10.0, max_value=500.0, key=f"far_{key}")
    with col6:
        floors = st.selectbox("階数", [1, 2, 3], index=1, key=f"floors_{key}")

    return SiteInput(pref=pref, area_sqm=area, land_price=land,
                     bcr=bcr, far=far, floors=floors)


def input_build(key: str, pref: str = "神奈川", use_fixed: str | None = None) -> BuildInput:
    st.markdown('<div class="section-title">建築条件</div>', unsafe_allow_html=True)
    col1, col2, col3 = st.columns(3)
    with col1:
        if use_fixed:
            use = use_fixed
            st.selectbox("用途", ["戸建"], index=0, disabled=True, key=f"use_{key}")
        else:
            use = st.selectbox("用途", ["kodate", "apart"],
                               format_func=lambda x: "戸建" if x == "kodate" else "アパート",
                               key=f"use_{key}")
    with col2:
        struct = st.selectbox("構造", ["木造", "鉄骨", "RC"], key=f"struct_{key}")
    with col3:
        grade_label = st.selectbox("グレード", ["エコノミー", "スタンダード", "ハイグレード"],
                                   index=1, key=f"grade_{key}")

    grade_map = {"エコノミー": "min", "スタンダード": "mid", "ハイグレード": "max"}
    grade = grade_map[grade_label]
    use_key = use if not use_fixed else "kodate"
    default_tsubo = get_default_tsubo(use_key, struct, grade)
    grade_unit = UNIT_TABLE.get(use_key, UNIT_TABLE["kodate"]).get(struct, {})
    grade_unit = UNIT_TABLE.get(use_key, UNIT_TABLE["kodate"]).get(struct, {})

    # グレード/構造/用途が変わったら坪単価をリセット
    state_key = f"tsubo_config_{key}"
    current_config = f"{use_key}_{struct}_{grade}"
    if st.session_state.get(state_key) != current_config:
        st.session_state[f"tsubo_{key}"] = float(default_tsubo)
        st.session_state[state_key] = current_config

    corr = PREF_CORRECTION.get(pref, 1.0)
    def adj(v): return round(v * corr)
    st.markdown(
        f'<div style="font-size:12px;color:#aaa;margin-bottom:4px;">' +
        f'建築単価（万円/坪）地域補正後参考 → ' +
        f'エコノミー <b>{adj(grade_unit.get("min",0))}</b> ／ ' +
        f'スタンダード <b>{adj(grade_unit.get("mid",0))}</b> ／ ' +
        f'ハイグレード <b>{adj(grade_unit.get("max",0))}</b>' +
        f'（{struct}・補正×{corr}）</div>',
        unsafe_allow_html=True,
    )
    tsubo = st.number_input(
        "坪単価（万円/坪）",
        min_value=30.0, max_value=200.0,
        step=1.0,
        key=f"tsubo_{key}"
    )

    st.markdown('<div class="section-title" style="margin-top:12px;">外構費用</div>', unsafe_allow_html=True)
    col_g1, col_g2 = st.columns(2)
    with col_g1:
        gaiko_mode = st.radio("外構入力方法", ["グレード自動計算", "手動入力"],
                              horizontal=True, key=f"gaiko_mode_{key}")
    with col_g2:
        if gaiko_mode == "グレード自動計算":
            gaiko_grade = st.selectbox("外構グレード", list(GAIKO_TABLE.keys()),
                                       index=1, key=f"gaiko_grade_{key}")
            gaiko_manual = None
        else:
            gaiko_grade = "スタンダード"
            gaiko_manual = st.number_input("外構費用（万円）", value=200,
                                           min_value=0, key=f"gaiko_manual_{key}")

    return BuildInput(
        use=use if not use_fixed else "kodate",
        structure=struct,
        grade=grade,
        tsubo_price=tsubo,
        gaiko_grade=gaiko_grade,
        gaiko_manual=gaiko_manual,
    )


def input_loan(key: str) -> LoanInput:
    st.markdown('<div class="section-title">ローン条件</div>', unsafe_allow_html=True)
    col1, col2 = st.columns(2)
    with col1:
        down = st.number_input("頭金・自己資金（万円）", value=500, min_value=0, key=f"down_{key}")
    with col2:
        st.write("")

    rate = st.slider("金利（年率%）", min_value=0.3, max_value=5.0,
                     value=1.8, step=0.1, key=f"rate_{key}")
    years = st.slider("返済期間（年）", min_value=10, max_value=35,
                      value=25, step=1, key=f"years_{key}")

    return LoanInput(down=down, annual_rate=rate, years=years)


def show_cost(cost, is_client: bool):
    st.markdown('<div class="section-title">事業費内訳</div>', unsafe_allow_html=True)
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("土地費", f"{cost.land_price:,}万円", f"{cost.land_pct}%")
    with col2:
        st.metric("建築費（地域補正済）", f"{cost.build_cost:,}万円",
                  f"{cost.build_pct}% / {cost.adjusted_tsubo_price}万/坪")
    with col3:
        st.metric("外構費用", f"{cost.gaiko_cost:,}万円", f"{cost.gaiko_pct}%")

    st.progress(cost.land_pct / 100)
    st.markdown(
        f'<div class="cost-detail">'
        f'総事業費 <b>{cost.total_cost:,}万円</b>　'
        f'延床面積 <b>{cost.floor_area_sqm}㎡（{cost.floor_area_tsubo}坪）</b>　'
        f'建築面積 <b>{cost.build_area_sqm}㎡</b>'
        f'</div>',
        unsafe_allow_html=True,
    )


def show_loan(loan, is_client: bool):
    st.markdown('<div class="section-title">ローン</div>', unsafe_allow_html=True)
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("借入額", f"{loan.loan_amount:,}万円")
    col2.metric("月返済", f"{loan.monthly_payment}万円")
    col3.metric("年返済", f"{loan.annual_payment}万円")
    if not is_client:
        col4.metric("総返済", f"{loan.total_payment:,}万円")


# ════════════════════════════════════════════════════════════════════
# 投資・建売タブ
# ════════════════════════════════════════════════════════════════════
with tab_inv:
    with st.expander("物件・建築・ローン条件", expanded=True):
        site_i = input_site("inv")
        st.divider()
        build_i = input_build("inv", pref=site_i.pref)
        st.divider()

        st.markdown('<div class="section-title">収益・出口条件</div>', unsafe_allow_html=True)
        col1, col2, col3 = st.columns(3)
        with col1:
            rent = st.number_input("年間賃料収入（万円）", value=0, min_value=0, key="rent_inv")
        with col2:
            vacancy = st.slider("空室率（%）", 0, 30, 10, key="vacancy_inv")
        with col3:
            exit_price = st.number_input("出口想定価格（万円）", value=0, min_value=0, key="exit_inv")

        loan_i = input_loan("inv")

    # 計算
    inv_input = InvestInput(annual_rent=rent, vacancy_rate=vacancy, exit_price=exit_price)
    r = run_all(site_i, build_i, loan_i, inv=inv_input)
    cost_i, loan_res_i, inv_res = r["cost"], r["loan"], r["invest"]

    st.divider()
    show_cost(cost_i, is_client)
    st.divider()
    show_loan(loan_res_i, is_client)
    st.divider()

    st.markdown('<div class="section-title">チェック結果</div>', unsafe_allow_html=True)
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("表面利回り", f"{inv_res.yield_rate}%")
        st.markdown(badge(inv_res.yield_judge), unsafe_allow_html=True)
    with col2:
        st.metric("DSCR", f"{inv_res.dscr}")
        st.markdown(badge(inv_res.dscr_judge), unsafe_allow_html=True)
    with col3:
        if not is_client:
            st.metric("返済負担率", f"{inv_res.burden_ratio}%")
            st.markdown(badge(inv_res.burden_judge), unsafe_allow_html=True)
    with col4:
        if not is_client and exit_price > 0:
            profit_color = "normal" if inv_res.profit >= 0 else "inverse"
            st.metric("出口利益", inv_res.profit_judge)


# ════════════════════════════════════════════════════════════════════
# 居住用タブ
# ════════════════════════════════════════════════════════════════════
with tab_res:
    with st.expander("物件・建築・ローン条件", expanded=True):
        site_r = input_site("res")
        st.divider()
        build_r = input_build("res", pref=site_r.pref, use_fixed="kodate")
        st.divider()

        st.markdown('<div class="section-title">年収・返済目標</div>', unsafe_allow_html=True)
        income = st.slider("世帯年収（万円）", min_value=300, max_value=2000,
                           value=700, step=50, key="income_res")
        target_ratio = st.slider("返済負担率の目標（%）", min_value=15, max_value=35,
                                 value=25, step=1, key="target_res")

        loan_r = input_loan("res")

    # 計算
    res_input = ResidenceInput(household_income=income, target_burden_ratio=target_ratio)
    r2 = run_all(site_r, build_r, loan_r, res=res_input)
    cost_r, loan_res_r, res_res = r2["cost"], r2["loan"], r2["residence"]

    st.divider()
    show_cost(cost_r, is_client)
    st.divider()
    show_loan(loan_res_r, is_client)
    st.divider()

    st.markdown('<div class="section-title">チェック結果</div>', unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        st.metric("月々の返済額", f"{loan_res_r.monthly_payment}万円")
        st.metric("返済負担率", f"{res_res.actual_burden_ratio}%",
                  delta=f"目標 {target_ratio}%")
        st.markdown(badge(res_res.burden_judge), unsafe_allow_html=True)

    with col2:
        st.metric("借入可能額（年収ベース）", f"{res_res.max_loan_by_income:,}万円")
        delta_label = (
            f"+{res_res.surplus_or_deficit:,}万円 余裕"
            if res_res.surplus_or_deficit >= 0
            else f"{res_res.surplus_or_deficit:,}万円 不足"
        )
        st.metric("実際の借入額", f"{loan_res_r.loan_amount:,}万円", delta=delta_label)
        st.markdown(badge(res_res.budget_judge), unsafe_allow_html=True)

    # 返済負担率バー
    st.divider()
    ratio_pct = min(res_res.actual_burden_ratio / 40, 1.0)
    st.progress(ratio_pct, text=f"返済負担率 {res_res.actual_burden_ratio}%（目標 {target_ratio}%）")
