"""
The Witcher III — Enhanced Data Compendium v2
Advanced interactive analytics with Smart Tools.
Run:  streamlit run app.py
"""

from __future__ import annotations

import re, warnings
from collections import Counter

import networkx as nx
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from PIL import Image

warnings.filterwarnings("ignore")

# ════════════════════════════════════════════════════════════════════════════
# PAGE CONFIG & THEME
# ════════════════════════════════════════════════════════════════════════════

st.set_page_config(page_title="Witcher III Compendium", page_icon="⚔️",
                   layout="wide", initial_sidebar_state="expanded")

GOLD, RED, DARK   = "#c9a84c", "#8b2020", "#0d1117"
PAPER, TEXT, BORDER = "#161b22", "#c9d1d9", "#30363d"
BLUE, GREEN, PURPLE = "#4a9eff", "#52b788", "#a371f7"
GR  = [[0,"#0f3460"],[0.5,RED],[1.0,GOLD]]
GR2 = [[0,"#0f3460"],[1.0,GOLD]]
CAT_COLORS = [GOLD, RED, BLUE, GREEN, PURPLE, "#f78166", "#79c0ff"]
# Semi-transparent fills for Plotly (rgba, since plotly rejects 8-digit hex)
GOLD_A = "rgba(201,168,76,0.20)"
RED_A  = "rgba(139,32,32,0.20)"
BLUE_A = "rgba(74,158,255,0.20)"
GREEN_A= "rgba(82,183,136,0.20)"

st.markdown(f"""<style>
.stApp{{background:{DARK}}}
[data-testid="stSidebar"]{{background:{PAPER};border-right:1px solid {BORDER}}}
[data-testid="metric-container"]{{background:linear-gradient(135deg,{PAPER},#1c2333);
  border:1px solid {GOLD};border-radius:10px;padding:14px 20px}}
[data-testid="stMetricLabel"] p{{color:{TEXT}!important;font-size:.80rem;text-transform:uppercase;letter-spacing:.6px}}
[data-testid="stMetricValue"]{{color:{GOLD}!important;font-size:1.8rem!important}}
h1{{color:{GOLD}!important;border-bottom:2px solid {GOLD};padding-bottom:6px}}
h2{{color:{GOLD}!important}} h3,h4{{color:{TEXT}!important}}
button[data-baseweb="tab"]{{color:{TEXT}!important;font-weight:500}}
button[data-baseweb="tab"][aria-selected="true"]{{color:{GOLD}!important;border-bottom:2px solid {GOLD}!important;font-weight:700}}
hr{{border-color:{BORDER}}}
.badge{{display:inline-block;padding:2px 10px;border-radius:20px;font-size:.78rem;font-weight:600;margin:2px}}
.badge-gold{{background:rgba(201,168,76,0.15);color:{GOLD};border:1px solid {GOLD}}}
.badge-red{{background:rgba(139,32,32,0.25);color:#ff6b6b;border:1px solid {RED}}}
.badge-blue{{background:rgba(74,158,255,0.15);color:{BLUE};border:1px solid {BLUE}}}
.badge-green{{background:rgba(82,183,136,0.15);color:{GREEN};border:1px solid {GREEN}}}
.stat-bar-bg{{background:{BORDER};border-radius:4px;height:8px;margin:3px 0 8px}}
.stat-bar-fill{{background:linear-gradient(90deg,{RED},{GOLD});border-radius:4px;height:8px}}
</style>""", unsafe_allow_html=True)

# ════════════════════════════════════════════════════════════════════════════
# DATA
# ════════════════════════════════════════════════════════════════════════════

@st.cache_data
def load_all():
    return (pd.read_csv("characters.csv"), pd.read_csv("monsters.csv"),
            pd.read_csv("weapons.csv"),    pd.read_csv("armors.csv"))

chars, monsters, weapons, armors = load_all()

def _parse_avg(val) -> float:
    if val is None or (isinstance(val, float) and np.isnan(val)): return np.nan
    s = str(val).strip()
    m = re.match(r"([\d.]+)\s*-\s*([\d.]+)", s)
    if m: return (float(m.group(1))+float(m.group(2)))/2.0
    m = re.match(r"([\d.]+)", s)
    return float(m.group(1)) if m else np.nan

@st.cache_data
def build_globals(weapons_df, armors_df, monsters_df):
    wpn = weapons_df.copy()
    wpn["AvgDamage"] = wpn["Damage"].apply(_parse_avg)
    wpn["Price_n"]   = pd.to_numeric(wpn["Price"],  errors="coerce")
    wpn["Weight_n"]  = pd.to_numeric(wpn["Weight"], errors="coerce")
    arm = armors_df.copy()
    arm["AvgProt"]   = arm["Protection"].apply(_parse_avg)
    arm["Price_n"]   = pd.to_numeric(arm["Price"],  errors="coerce")
    arm["Weight_n"]  = pd.to_numeric(arm["Weight"], errors="coerce")
    loc_map: dict[str,list[str]] = {}
    for _, r in monsters_df.iterrows():
        for loc in str(r.get("Occurrence","")).split(","):
            loc = loc.strip()
            if loc and loc != "nan": loc_map.setdefault(loc,[]).append(r["name"])
    DIFF_BONUS = {"Vampire":25,"Specter":20,"Relict":15,"Cursed":10,"Hybrid":5,
                  "Elementa":10,"Ogroid":0,"Necrophage":0,"Insectoid":0,"Beast":-10}
    def diff(r):
        v = [x.strip() for x in str(r.get("VulnerableTo","")).split(",")
             if x.strip() and x.strip()!="nan"]
        return min(100, max(0,8-len(v))*12 + DIFF_BONUS.get(str(r.get("Class","")),0))
    mon = monsters_df.copy()
    mon["Difficulty"] = mon.apply(diff, axis=1)
    return wpn, arm, loc_map, mon

wpn_full, arm_full, LOC_MAP, monsters = build_globals(weapons, armors, monsters)

W_DMG_MAX  = wpn_full["AvgDamage"].max(skipna=True) or 1
W_PRC_MAX  = wpn_full["Price_n"].max(skipna=True)   or 1
W_WGT_MAX  = wpn_full["Weight_n"].max(skipna=True)  or 1
A_PROT_MAX = arm_full["AvgProt"].max(skipna=True)   or 1
A_PRC_MAX  = arm_full["Price_n"].max(skipna=True)   or 1
A_WGT_MAX  = arm_full["Weight_n"].max(skipna=True)  or 1

# ════════════════════════════════════════════════════════════════════════════
# HELPERS
# ════════════════════════════════════════════════════════════════════════════

BASE_THEME = dict(plot_bgcolor=PAPER, paper_bgcolor=DARK,
                  font=dict(color=TEXT,family="monospace"),
                  title_font=dict(color=GOLD,size=15),
                  legend=dict(bgcolor="rgba(0,0,0,0)",bordercolor=BORDER))

def styled(fig,h=None,**kw):
    d={**BASE_THEME,**kw}
    if h: d["height"]=h
    fig.update_layout(**d)
    fig.update_xaxes(gridcolor="#21262d",zerolinecolor=BORDER)
    fig.update_yaxes(gridcolor="#21262d",zerolinecolor=BORDER)
    return fig

parse_avg = _parse_avg

def vcount(s,col="Value"):
    vc=s.dropna().value_counts().reset_index(); vc.columns=[col,"Count"]; return vc

def open_img(path):
    if not path or (isinstance(path,float) and np.isnan(path)): return None
    try:
        # Normalize Windows backslashes → forward slashes (required on Linux/Streamlit Cloud)
        return Image.open(str(path).replace("\\", "/"))
    except Exception: return None

def gallery(df,img_col="local_image_path",name_col="name",sub_col=None,n_cols=5,page_size=25,key="gal"):
    valid=df[df[img_col].notna()].reset_index(drop=True)
    if valid.empty: return st.info("No images.")
    pages=max(1,(len(valid)-1)//page_size+1)
    pg=(st.slider(f"Page 1–{pages}",1,pages,1,key=key)-1) if pages>1 else 0
    for i in range(0,len(valid.iloc[pg*page_size:(pg+1)*page_size]),n_cols):
        chunk=valid.iloc[pg*page_size+i:pg*page_size+i+n_cols]
        for w,(_, r) in zip(st.columns(n_cols),chunk.iterrows()):
            img=open_img(r[img_col])
            cap=str(r[name_col])+(f"\n{r[sub_col]}" if sub_col and pd.notna(r.get(sub_col,"")) else "")
            if img: w.image(img,caption=cap,use_container_width=True)
            else:   w.markdown(f"**{r[name_col]}**")

def dl_csv(df,label="⬇️ CSV",fname="data.csv",key="dl"):
    st.download_button(label,df.to_csv(index=False).encode("utf-8"),fname,"text/csv",key=key)

def radar(cats,va,vb,na,nb,title=""):
    cl=cats+[cats[0]]; vaa=va+[va[0]]; vbb=vb+[vb[0]]
    fig=go.Figure()
    fig.add_trace(go.Scatterpolar(r=vaa,theta=cl,fill="toself",name=na,line_color=GOLD,fillcolor=GOLD_A))
    fig.add_trace(go.Scatterpolar(r=vbb,theta=cl,fill="toself",name=nb,line_color=RED, fillcolor=RED_A))
    fig.update_layout(**BASE_THEME,title=title,height=380,
        polar=dict(bgcolor=PAPER,
            radialaxis=dict(visible=True,range=[0,100],tickfont=dict(color=TEXT),gridcolor=BORDER,linecolor=BORDER),
            angularaxis=dict(color=TEXT,gridcolor=BORDER,linecolor=BORDER)))
    return fig

def _safe(v):
    """Convert any numeric-ish value to float, treating None/NaN as 0.0."""
    if v is None: return 0.0
    try:
        f = float(v)
        return 0.0 if np.isnan(f) else f
    except (TypeError, ValueError): return 0.0

def wpn_scores(r):
    return {"Damage":  min(100,100*_safe(parse_avg(r.get("Damage",np.nan)))/W_DMG_MAX),
            "Value":   100-min(100,100*_safe(r.get("Price_n",0))/W_PRC_MAX),
            "Agility": 100-min(100,100*_safe(r.get("Weight_n",0))/W_WGT_MAX),
            "Special": min(100,len(str(r.get("Effects","")))*1.5),
            "Tier":    {"Common":20,"Crafted":60,"Relic":100}.get(str(r.get("Category","")),40)}

def arm_scores(r):
    return {"Protection":min(100,100*_safe(parse_avg(r.get("Protection",np.nan)))/A_PROT_MAX),
            "Value":     100-min(100,100*_safe(r.get("Price_n",0))/A_PRC_MAX),
            "Mobility":  100-min(100,100*_safe(r.get("Weight_n",0))/A_WGT_MAX),
            "Special":   min(100,len(str(r.get("Effects","")))*1.5),
            "Tier":      {"Common":20,"Crafted":60,"Relic":100}.get(str(r.get("Category","")),40)}

def badge(txt,kind="gold"):
    return f'<span class="badge badge-{kind}">{txt}</span>'

def stat_bar(pct,label):
    pct=min(100,max(0,pct))
    return (f"<div style='font-size:.78rem;color:{TEXT}'>{label}"
            f"<span style='float:right;color:{GOLD}'>{pct:.0f}</span></div>"
            f"<div class='stat-bar-bg'><div class='stat-bar-fill' style='width:{pct}%'></div></div>")

PREP = {"Necrophage Oil":"Apply Necrophage Oil to sword","Insectoid Oil":"Apply Insectoid Oil to sword",
        "Vampire Oil":"Apply Vampire Oil to sword","Beast Oil":"Apply Beast Oil to sword",
        "Cursed Oil":"Apply Cursed Oil to sword","Hybrid Oil":"Apply Hybrid Oil to sword",
        "Relict Oil":"Apply Relict Oil to sword","Ogroid Oil":"Apply Ogroid Oil to sword",
        "Elementa Oil":"Apply Elementa Oil to sword","Draconid Oil":"Apply Draconid Oil to sword",
        "Specter Oil":"Apply Specter Oil to sword",
        "Igni":"🔥 Igni — area damage & burning","Yrden":"🔯 Yrden — slows & reveals hidden enemies",
        "Axii":"💫 Axii — staggers large monsters","Quen":"🛡️ Quen — absorb one hit",
        "Aard":"💨 Aard — knockback & stagger","Dimeritium Bomb":"💣 Dimeritium Bomb — disrupts magic",
        "Moon Dust":"💣 Moon Dust — prevents shapeshifting","Devil's Puffball":"💣 Puffball — poison cloud",
        "Grapeshot":"💣 Grapeshot — anti-aerial","Golden Oriole":"🧪 Golden Oriole — cure venom",
        "Thunderbolt":"🧪 Thunderbolt — boost attack","Swallow":"🧪 Swallow — fast healing"}

WITCHER_SETS = {"🐺 Wolven":r"Wolven|Wolf ","🦅 Griffin":r"Griffin","🐻 Ursine":r"Ursine","🐱 Feline":r"Feline"}

# ════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ════════════════════════════════════════════════════════════════════════════

with st.sidebar:
    st.markdown(f"<h2 style='color:{GOLD};text-align:center;margin:0'>⚔️ Witcher III</h2>", unsafe_allow_html=True)
    st.markdown(f"<p style='color:#8b949e;text-align:center;font-size:.75rem;margin:2px 0 8px'>Data Compendium v2</p>", unsafe_allow_html=True)
    st.markdown("---")
    page = st.radio("nav",[
        "🏠  Overview","👤  Characters","🐉  Monsters",
        "⚔️  Weapons","🛡️  Armors","🔮  Smart Toolkit"],
        label_visibility="collapsed")
    st.markdown("---")
    st.markdown(f"<p style='color:{GOLD};font-weight:700;font-size:.85rem;'>🔍 Global Search</p>", unsafe_allow_html=True)
    gq = st.text_input("Search all categories", placeholder="e.g. Skellige, silver…",
                        label_visibility="collapsed", key="gsearch")
    if gq:
        rows=[]
        for df_,cat in [(chars,"Character"),(monsters,"Monster"),(weapons,"Weapon"),(armors,"Armor")]:
            for _,r in df_[df_["name"].str.contains(gq,case=False,na=False)].iterrows():
                rows.append({"Cat":cat,"Name":r["name"],
                              "Detail":str(r.get("Race",r.get("Class",r.get("Type","—"))))})
        st.dataframe(pd.DataFrame(rows) if rows else pd.DataFrame(columns=["Cat","Name","Detail"]),
                     use_container_width=True, hide_index=True)
    st.markdown("---")
    st.markdown(f"<p style='color:#8b949e;font-size:.70rem;'>Source: <a href='https://github.com/diwashrestha/WitcherAPI' style='color:{GOLD}'>WitcherAPI</a><br>"
                f"👤{len(chars)} · 🐉{len(monsters)} · ⚔️{len(weapons)} · 🛡️{len(armors)}</p>",
                unsafe_allow_html=True)

# ════════════════════════════════════════════════════════════════════════════
# OVERVIEW
# ════════════════════════════════════════════════════════════════════════════

if page == "🏠  Overview":
    st.title("⚔️ The Witcher III — Data Compendium")
    st.caption("Comprehensive interactive analytics · Characters · Monsters · Weapons · Armors")

    m1,m2,m3,m4=st.columns(4)
    m1.metric("👤 Characters",len(chars),  f"{chars['Race'].nunique()} races")
    m2.metric("🐉 Monsters",  len(monsters),f"{monsters['Class'].nunique()} classes")
    m3.metric("⚔️ Weapons",   len(weapons), f"{weapons['Type'].nunique()} types")
    m4.metric("🛡️ Armors",    len(armors),  f"{armors['Type'].nunique()} slots")
    st.markdown("---")

    c1,c2=st.columns(2)
    with c1:
        mc=vcount(monsters["Class"],"Class")
        fig=px.pie(mc,values="Count",names="Class",hole=0.45,title="Monster Classes",
                   color_discrete_sequence=px.colors.qualitative.Pastel)
        fig.update_traces(textinfo="label+percent",marker=dict(line=dict(color=DARK,width=1)))
        st.plotly_chart(styled(fig,h=340),use_container_width=True)
    with c2:
        fig=px.histogram(monsters,x="Difficulty",color="Class",nbins=20,
                         color_discrete_sequence=px.colors.qualitative.Set3,
                         title="Threat Score Distribution",barmode="stack",
                         labels={"Difficulty":"Threat Score (0–100)"})
        fig.update_layout(showlegend=False)
        st.plotly_chart(styled(fig,h=340),use_container_width=True)

    c3,c4=st.columns(2)
    with c3:
        e=wpn_full[wpn_full["AvgDamage"].notna()]
        if not e.empty:
            cd_=e.groupby("Category")["AvgDamage"].mean().reset_index()
            fig=px.bar(cd_.sort_values("AvgDamage",ascending=False),x="Category",y="AvgDamage",
                       text=cd_.sort_values("AvgDamage",ascending=False)["AvgDamage"].round(0),
                       color="AvgDamage",color_continuous_scale=GR,title="Avg Weapon Damage by Category")
            fig.update_traces(textposition="outside")
            fig.update_layout(coloraxis_showscale=False,xaxis_title="",yaxis_title="Avg Damage")
            st.plotly_chart(styled(fig,h=310),use_container_width=True)
    with c4:
        e2=arm_full[arm_full["AvgProt"].notna()]
        if not e2.empty:
            cp_=e2.groupby("Category")["AvgProt"].mean().reset_index()
            fig=px.bar(cp_.sort_values("AvgProt",ascending=False),x="Category",y="AvgProt",
                       text=cp_.sort_values("AvgProt",ascending=False)["AvgProt"].round(0),
                       color="AvgProt",color_continuous_scale=GR2,title="Avg Armor Protection by Category")
            fig.update_traces(textposition="outside")
            fig.update_layout(coloraxis_showscale=False,xaxis_title="",yaxis_title="Avg Protection")
            st.plotly_chart(styled(fig,h=310),use_container_width=True)

    st.markdown("---"); st.markdown("### 🌐 Interactive Sunburst — Full Dataset")
    sun=[]
    for cls,n in monsters["Class"].value_counts().items(): sun.append({"Cat":"Monsters","Sub":str(cls),"N":int(n)})
    for t,n in weapons["Type"].dropna().value_counts().items(): sun.append({"Cat":"Weapons","Sub":str(t),"N":int(n)})
    for t,n in armors["Type"].dropna().value_counts().items(): sun.append({"Cat":"Armors","Sub":str(t),"N":int(n)})
    for r,n in chars["Race"].dropna().value_counts().items(): sun.append({"Cat":"Characters","Sub":str(r),"N":int(n)})
    fig=px.sunburst(pd.DataFrame(sun),path=["Cat","Sub"],values="N",color="Cat",
                    color_discrete_map={"Characters":GOLD,"Monsters":RED,"Weapons":BLUE,"Armors":GREEN})
    fig.update_layout(height=540)
    st.plotly_chart(styled(fig),use_container_width=True)

    st.markdown("---"); st.markdown("### 💀 Top 10 Most Dangerous Monsters")
    top10=monsters.nlargest(10,"Difficulty")
    g1,g2=st.columns([1,2])
    with g1:
        fig=px.bar(top10.sort_values("Difficulty"),x="Difficulty",y="name",orientation="h",
                   color="Difficulty",color_continuous_scale=GR,text="Difficulty")
        fig.update_layout(yaxis_title="",coloraxis_showscale=False)
        st.plotly_chart(styled(fig,h=370),use_container_width=True)
    with g2:
        gallery(top10,name_col="name",sub_col="Class",n_cols=5,page_size=10,key="top_gal")

    st.markdown("---"); st.markdown("### 🎮 Featured Characters")
    feat=chars[chars["name"].isin(["Geralt of Rivia","Yennefer of Vengerberg","Ciri","Triss",
                                    "Dandelion","Eredin","Gaunter O'Dimm","Emhyr var Emreis"])]
    gallery(feat,name_col="name",sub_col="Profession",n_cols=4,page_size=8,key="feat")

# ════════════════════════════════════════════════════════════════════════════
# CHARACTERS
# ════════════════════════════════════════════════════════════════════════════

elif page == "👤  Characters":
    with st.sidebar:
        st.markdown("### Filters")
        c_s=st.text_input("Name",key="cs"); c_r=st.multiselect("Race",sorted(chars["Race"].dropna().unique()))
        c_g=st.multiselect("Gender",sorted(chars["Gender"].dropna().unique()))
        c_p=st.multiselect("Profession",sorted(chars["Profession"].dropna().unique()))
        c_n=st.multiselect("Nationality",sorted(chars["Nationality"].dropna().unique()))

    df=chars.copy()
    if c_s: df=df[df["name"].str.contains(c_s,case=False,na=False)]
    if c_r: df=df[df["Race"].isin(c_r)]
    if c_g: df=df[df["Gender"].isin(c_g)]
    if c_p: df=df[df["Profession"].isin(c_p)]
    if c_n: df=df[df["Nationality"].isin(c_n)]

    st.title("👤 Characters Compendium"); st.caption(f"**{len(df)}** / {len(chars)} characters")
    tab1,tab2,tab3,tab4,tab5=st.tabs(["📊 Demographics","🕸️ Network","🖼️ Gallery","📖 Profile","📋 Table"])

    with tab1:
        m1,m2,m3,m4=st.columns(4)
        m1.metric("Characters",len(df)); m2.metric("Races",df["Race"].nunique())
        m3.metric("Professions",df["Profession"].nunique()); m4.metric("Nations",df["Nationality"].nunique())
        st.markdown("---")
        r1,r2=st.columns(2)
        with r1:
            gd=vcount(df["Gender"],"Gender")
            fig=px.pie(gd,values="Count",names="Gender",hole=0.5,title="Gender Split",
                       color_discrete_sequence=[GOLD,RED,BLUE,GREEN])
            fig.update_traces(textinfo="label+percent+value",marker=dict(line=dict(color=DARK,width=2)))
            st.plotly_chart(styled(fig,h=320),use_container_width=True)
        with r2:
            rd=vcount(df["Race"],"Race")
            fig=px.bar(rd,x="Race",y="Count",text="Count",color="Count",color_continuous_scale=GR,title="Race Distribution")
            fig.update_traces(textposition="outside"); fig.update_layout(coloraxis_showscale=False,xaxis_tickangle=-30,xaxis_title="")
            st.plotly_chart(styled(fig,h=320),use_container_width=True)
        r3,r4=st.columns(2)
        with r3:
            pf=vcount(df["Profession"],"Profession")
            fig=px.treemap(pf,path=["Profession"],values="Count",color="Count",color_continuous_scale=GR2,title="Professions")
            fig.update_layout(margin=dict(t=35,l=5,r=5,b=5))
            st.plotly_chart(styled(fig,h=320),use_container_width=True)
        with r4:
            nd=vcount(df["Nationality"],"Nationality").head(12)
            fig=px.bar(nd,x="Count",y="Nationality",orientation="h",text="Count",color="Count",color_continuous_scale=GR2,title="Top Nationalities")
            fig.update_layout(yaxis=dict(autorange="reversed"),coloraxis_showscale=False,yaxis_title="")
            st.plotly_chart(styled(fig,h=320),use_container_width=True)
        st.markdown("---")
        crs=df.groupby(["Race","Gender"]).size().unstack(fill_value=0)
        crs=crs.loc[crs.sum(axis=1).sort_values(ascending=False).index]
        fig=px.imshow(crs,color_continuous_scale=GR,text_auto=True,aspect="auto",title="Race × Gender Heatmap")
        fig.update_layout(height=max(240,len(crs)*32),coloraxis_showscale=False)
        st.plotly_chart(styled(fig),use_container_width=True)
        ab_words=[w.strip() for ab in df["Abilities"].dropna() for w in str(ab).split(",") if w.strip()]
        if ab_words:
            ab_df=pd.DataFrame(Counter(ab_words).most_common(20),columns=["Ability","Count"])
            fig=px.bar(ab_df,x="Count",y="Ability",orientation="h",text="Count",
                       color="Count",color_continuous_scale=[PAPER,BLUE,GOLD],title="Most Common Abilities")
            fig.update_layout(yaxis=dict(autorange="reversed"),coloraxis_showscale=False,yaxis_title="")
            st.plotly_chart(styled(fig,h=440),use_container_width=True)

    with tab2:
        st.markdown("#### 🕸️ Character Relationship Network (by Nationality)")
        G=nx.Graph()
        net_df=df.copy(); net_df["Nationality"]=net_df["Nationality"].fillna("Unknown")
        for nat,grp in net_df.groupby("Nationality")["name"]:
            names=list(grp)
            for n in names: G.add_node(n,nat=nat)
            for i,n1 in enumerate(names):
                for n2 in names[i+1:]: G.add_edge(n1,n2)
        if len(G.nodes)>0:
            pos=nx.spring_layout(G,seed=42,k=2.5)
            ex,ey=[],[]
            for u,v in G.edges():
                x0,y0=pos[u]; x1,y1=pos[v]; ex+=[x0,x1,None]; ey+=[y0,y1,None]
            nx_=[pos[n][0] for n in G.nodes]; ny_=[pos[n][1] for n in G.nodes]
            deg_=[G.degree(n) for n in G.nodes]; nat_=[G.nodes[n].get("nat","?") for n in G.nodes]
            fig=go.Figure()
            fig.add_trace(go.Scatter(x=ex,y=ey,mode="lines",line=dict(width=0.5,color=BORDER),hoverinfo="none"))
            fig.add_trace(go.Scatter(x=nx_,y=ny_,mode="markers+text",
                          marker=dict(size=[8+d*3 for d in deg_],color=deg_,colorscale=GR,line=dict(color=DARK,width=1)),
                          text=list(G.nodes),textposition="top center",textfont=dict(size=8,color=TEXT),
                          customdata=list(zip(nat_,deg_)),
                          hovertemplate="<b>%{text}</b><br>Nation:%{customdata[0]}<br>Connections:%{customdata[1]}<extra></extra>"))
            fig.update_layout(**BASE_THEME,height=520,showlegend=False,
                              xaxis=dict(showgrid=False,zeroline=False,showticklabels=False),
                              yaxis=dict(showgrid=False,zeroline=False,showticklabels=False))
            st.plotly_chart(fig,use_container_width=True)

    with tab3:
        gc1,gc2=st.columns([3,1])
        gs=gc1.selectbox("Sort by",["name","Race","Gender","Profession","Nationality"],key="cgs")
        ga=gc2.checkbox("↑ Asc",True,key="cga")
        gallery(df.sort_values(gs,ascending=ga,na_position="last"),name_col="name",sub_col="Profession",n_cols=5,page_size=25,key="cgal")

    with tab4:
        names=df["name"].dropna().sort_values().tolist()
        if names:
            sel=st.selectbox("Character",names,key="cpsel")
            row=df[df["name"]==sel].iloc[0]
            ci,cd=st.columns([1,2])
            with ci:
                img=open_img(row["local_image_path"])
                if img: st.image(img,use_container_width=True)
            with cd:
                st.markdown(f"## {row['name']}")
                alias=str(row.get("Alias",""))
                if alias and alias not in("nan",""): st.markdown(f"*\"{alias}\"*")
                st.markdown("---")
                for lbl,k in [("🧬 Race","Race"),("⚧ Gender","Gender"),("🏴 Nationality","Nationality"),
                               ("💼 Profession","Profession"),("👑 Titles","Titles"),
                               ("💈 Hair","HairColor"),("👁️ Eyes","EyeColor"),("⚡ Abilities","Abilities")]:
                    v=str(row.get(k,""))
                    if v and v not in("nan",""): st.markdown(f"**{lbl}:** {v}")
            desc=str(row.get("Description",""))
            if desc and desc not in("nan",""): st.markdown("---"); st.info(desc)
        else: st.warning("No characters match filters.")

    with tab5:
        show=["id","name","Race","Gender","Nationality","Profession","Alias","HairColor","EyeColor"]
        st.dataframe(df[[c for c in show if c in df.columns]].fillna("—").reset_index(drop=True),
                     use_container_width=True,hide_index=True)
        dl_csv(df,"⬇️ Download Characters CSV","characters_filtered.csv","cdl")
        st.markdown("---"); st.markdown("#### 🔍 Biography Keyword Search")
        kw=st.text_input("Keyword",placeholder="e.g. Kaer Morhen, magic")
        if kw:
            hits=chars[chars["Description"].str.contains(kw,case=False,na=False)]
            (st.success(f"**{len(hits)}** mentions of *'{kw}'*") if not hits.empty else st.warning("No results."))
            for _,r in hits.iterrows():
                with st.expander(f"**{r['name']}** — {r.get('Profession','?')}"): st.write(r["Description"])

# ════════════════════════════════════════════════════════════════════════════
# MONSTERS
# ════════════════════════════════════════════════════════════════════════════

elif page == "🐉  Monsters":
    with st.sidebar:
        st.markdown("### Filters")
        ms=st.text_input("Name",key="mfs"); mc_=st.multiselect("Class",sorted(monsters["Class"].dropna().unique()))
        all_v=sorted({v.strip() for s in monsters["VulnerableTo"].dropna() for v in str(s).split(",") if v.strip()})
        mv=st.multiselect("Vulnerable to",all_v)
        diff_r=st.slider("Difficulty",0,100,(0,100),key="md")

    df=monsters.copy()
    if ms: df=df[df["name"].str.contains(ms,case=False,na=False)]
    if mc_: df=df[df["Class"].isin(mc_)]
    if mv:
        def _hv(v): return any(x.strip() in str(v) for x in mv)
        df=df[df["VulnerableTo"].apply(_hv)]
    df=df[df["Difficulty"].between(*diff_r)]

    st.title("🐉 Monsters Bestiary"); st.caption(f"**{len(df)}** / {len(monsters)} monsters")
    tab1,tab2,tab3,tab4,tab5=st.tabs(["📊 Analysis","🗺️ Vulnerability Matrix","🎯 Hunt Planner","🖼️ Gallery","📋 Table"])

    with tab1:
        m1,m2,m3,m4=st.columns(4)
        _unique_locs=len({l.strip() for occ in df["Occurrence"].dropna() for l in str(occ).split(",") if l.strip()})
        m1.metric("Monsters",len(df)); m2.metric("Classes",df["Class"].nunique())
        m3.metric("Locations",_unique_locs); m4.metric("Avg Threat",f"{df['Difficulty'].mean():.0f}/100")
        st.markdown("---")
        r1,r2=st.columns(2)
        with r1:
            cd=vcount(df["Class"],"Class")
            fig=px.pie(cd,values="Count",names="Class",hole=0.45,title="Class Distribution",
                       color_discrete_sequence=px.colors.qualitative.Set3)
            fig.update_traces(textinfo="label+value",marker=dict(line=dict(color=DARK,width=1)))
            st.plotly_chart(styled(fig,h=330),use_container_width=True)
        with r2:
            fig=px.strip(df,x="Class",y="Difficulty",color="Class",hover_name="name",
                         color_discrete_sequence=px.colors.qualitative.Set3,title="Difficulty per Class")
            fig.update_layout(showlegend=False,xaxis_tickangle=-30,xaxis_title="")
            st.plotly_chart(styled(fig,h=330),use_container_width=True)
        occ_a=[p.strip() for s in df["Occurrence"].dropna() for p in str(s).split(",") if p.strip()]
        occ_df=pd.DataFrame(Counter(occ_a).most_common(20),columns=["Location","Count"])
        fig=px.bar(occ_df,x="Count",y="Location",orientation="h",text="Count",
                   color="Count",color_continuous_scale=[PAPER,RED,GOLD],title="Most Common Hunting Grounds")
        fig.update_layout(yaxis=dict(autorange="reversed"),coloraxis_showscale=False,yaxis_title="")
        st.plotly_chart(styled(fig,h=440),use_container_width=True)
        fig=px.violin(df,x="Class",y="Difficulty",color="Class",box=True,points="all",hover_name="name",
                      color_discrete_sequence=px.colors.qualitative.Bold,title="Threat Level Distribution (Violin)")
        fig.update_layout(showlegend=False,xaxis_tickangle=-30,xaxis_title="")
        st.plotly_chart(styled(fig,h=400),use_container_width=True)

    with tab2:
        vrows=[{"Class":r["Class"],"V":v.strip()}
               for _,r in df.iterrows() if pd.notna(r.get("Class")) and pd.notna(r.get("VulnerableTo"))
               for v in str(r["VulnerableTo"]).split(",") if v.strip()]
        if vrows:
            vdf=pd.DataFrame(vrows); matrix=vdf.groupby(["Class","V"]).size().unstack(fill_value=0)
            fig=px.imshow(matrix,color_continuous_scale=GR,text_auto=True,aspect="auto",title="Class × Weakness Heatmap")
            fig.update_layout(height=max(300,len(matrix)*40),xaxis_tickangle=-30)
            st.plotly_chart(styled(fig),use_container_width=True)
            r1v,r2v=st.columns(2)
            with r1v:
                tv=vdf["V"].value_counts().head(20).reset_index(); tv.columns=["Item/Sign","# Monsters"]
                fig=px.bar(tv,x="# Monsters",y="Item/Sign",orientation="h",text="# Monsters",
                           color="# Monsters",color_continuous_scale=[RED,GOLD],title="Most Effective Tools")
                fig.update_layout(yaxis=dict(autorange="reversed"),coloraxis_showscale=False,yaxis_title="")
                st.plotly_chart(styled(fig,h=460),use_container_width=True)
            with r2v:
                pc_=df.copy()
                pc_["#W"]=pc_["VulnerableTo"].apply(lambda x:len([v for v in str(x).split(",") if v.strip() and v.strip()!="nan"]) if pd.notna(x) else 0)
                fig=px.scatter(pc_,x="#W",y="Difficulty",color="Class",hover_name="name",
                               color_discrete_sequence=px.colors.qualitative.Set3,trendline="ols",
                               title="Weaknesses vs Difficulty",labels={"#W":"# Weaknesses"})
                st.plotly_chart(styled(fig,h=460),use_container_width=True)
        else: st.info("No vulnerability data for current filter.")

    with tab3:
        st.markdown("### 🎯 Monster Hunt Planner")
        m_names=df["name"].dropna().sort_values().tolist()
        if m_names:
            cs_,ci_=st.columns([2,1])
            sel_m=cs_.selectbox("Select monster",m_names,key="hunt_sel")
            mrow=df[df["name"]==sel_m].iloc[0]
            img=open_img(mrow["local_image_path"])
            if img: ci_.image(img,use_container_width=True)
            st.markdown("---")
            h1,h2,h3=st.columns(3)
            cls=str(mrow.get("Class","?"))
            h1.markdown(f"**Monster Class**<br>{badge(cls,'gold')}",unsafe_allow_html=True)
            dv=float(mrow.get("Difficulty",0))
            dlbl="Easy" if dv<30 else "Moderate" if dv<60 else "Dangerous" if dv<80 else "Deadly"
            dk="green" if dv<30 else "gold" if dv<60 else "red"
            h2.markdown(f"**Threat Level**<br>{badge(f'{dlbl} ({dv:.0f}/100)',dk)}",unsafe_allow_html=True)
            occ=str(mrow.get("Occurrence","Unknown"))
            h3.markdown(f"**Found in**<br>{badge(occ[:55]+'…' if len(occ)>55 else occ,'blue')}",unsafe_allow_html=True)
            st.markdown("---")
            sl,sr=st.columns(2)
            vulns=[v.strip() for v in str(mrow.get("VulnerableTo","")).split(",") if v.strip() and v.strip()!="nan"]
            with sl:
                st.markdown("#### 📊 Threat Profile")
                bars=(stat_bar(dv,"Overall Threat")+stat_bar(max(0,100-len(vulns)*18),"Resilience")+
                      stat_bar({"Vampire":90,"Specter":80,"Relict":70,"Cursed":60,"Hybrid":50,
                                "Elementa":65,"Ogroid":45,"Necrophage":35,"Insectoid":30,"Beast":20}.get(cls,50),"Class Danger"))
                st.markdown(bars,unsafe_allow_html=True)
                # Gauge chart
                fig=go.Figure(go.Indicator(mode="gauge+number",value=dv,
                    gauge=dict(axis=dict(range=[0,100],tickfont=dict(color=TEXT)),
                               bar=dict(color=GOLD),bgcolor=PAPER,bordercolor=BORDER,
                               steps=[dict(range=[0,30],color="#21262d"),dict(range=[30,60],color="#2a1800"),
                                      dict(range=[60,80],color="#3b1005"),dict(range=[80,100],color=RED)],
                               threshold=dict(line=dict(color=GOLD,width=4),thickness=0.75,value=dv)),
                    title=dict(text="Threat Score",font=dict(color=TEXT)),
                    number=dict(font=dict(color=GOLD))))
                fig.update_layout(**BASE_THEME,height=260)
                st.plotly_chart(fig,use_container_width=True)
            with sr:
                st.markdown("#### 🗡️ Combat Preparation")
                if vulns:
                    for v in vulns:
                        st.markdown(f"- ✅ **{v}** — {PREP.get(v,f'Use against: {v}')}")
                else: st.warning("No specific vulnerability data.")
            desc=str(mrow.get("Description",""))
            if desc and desc not in("nan",""): st.markdown("---"); st.markdown("#### 📖 Bestiary Entry"); st.info(desc)
            same=df[(df["Class"]==cls)&(df["name"]!=sel_m)]
            if not same.empty:
                st.markdown(f"---\n#### 🐉 Other {cls}s ({len(same)})")
                gallery(same,name_col="name",n_cols=5,page_size=10,key="same_gal")
        else: st.warning("No monsters match filters.")

    with tab4:
        mc1,mc2=st.columns([3,1])
        mgs=mc1.selectbox("Sort by",["name","Class","Difficulty"],key="mgs")
        mga=mc2.checkbox("↑ Asc",True,key="mga")
        gallery(df.sort_values(mgs,ascending=mga,na_position="last"),name_col="name",sub_col="Class",n_cols=5,page_size=25,key="mgal")

    with tab5:
        st.dataframe(df[["id","name","Class","Difficulty","VulnerableTo","Occurrence"]].fillna("—").reset_index(drop=True),
                     use_container_width=True,hide_index=True)
        dl_csv(df,"⬇️ Download Monsters CSV","monsters_filtered.csv","mdl")

# ════════════════════════════════════════════════════════════════════════════
# WEAPONS
# ════════════════════════════════════════════════════════════════════════════

elif page == "⚔️  Weapons":
    dv=wpn_full["AvgDamage"].dropna(); pv=wpn_full["Price_n"].dropna()
    with st.sidebar:
        st.markdown("### Filters")
        ws=st.text_input("Name",key="wfs"); wt=st.multiselect("Type",sorted(wpn_full["Type"].dropna().unique()))
        wc=st.multiselect("Category",sorted(wpn_full["Category"].dropna().unique()))
        dmg_r=st.slider("Avg Damage",float(dv.min()if not dv.empty else 0),float(dv.max()if not dv.empty else 500),
                         (float(dv.min()if not dv.empty else 0),float(dv.max()if not dv.empty else 500)),key="wdr")
        prc_r=st.slider("Price",float(pv.min()if not pv.empty else 0),float(pv.max()if not pv.empty else 10000),
                         (float(pv.min()if not pv.empty else 0),float(pv.max()if not pv.empty else 10000)),key="wpr")

    df=wpn_full.copy()
    if ws: df=df[df["name"].str.contains(ws,case=False,na=False)]
    if wt: df=df[df["Type"].isin(wt)]
    if wc: df=df[df["Category"].isin(wc)]
    df=df[(df["AvgDamage"].isna()|df["AvgDamage"].between(*dmg_r))&(df["Price_n"].isna()|df["Price_n"].between(*prc_r))]
    enriched=df[df["AvgDamage"].notna()]

    st.title("⚔️ Weapons Arsenal"); st.caption(f"**{len(df)}** / {len(weapons)} weapons  ·  {len(enriched)} with full stats")
    tab1,tab2,tab3,tab4,tab5=st.tabs(["📊 Stats","📐 3D & Parallel","🔄 Comparator","🖼️ Gallery","📋 Table"])

    with tab1:
        m1,m2,m3,m4=st.columns(4)
        m1.metric("Weapons",len(df)); m2.metric("Types",df["Type"].nunique())
        m3.metric("Avg Damage",f"{enriched['AvgDamage'].mean():.0f}"if not enriched.empty else "—")
        m4.metric("Avg Price",f"{df['Price_n'].mean():.0f}"if df["Price_n"].notna().any() else "—")
        st.markdown("---")
        r1,r2=st.columns(2)
        with r1:
            fig=px.pie(vcount(df["Type"],"Type"),values="Count",names="Type",hole=0.4,title="Type Split",
                       color_discrete_sequence=[GOLD,RED,BLUE,GREEN])
            fig.update_traces(textinfo="label+value+percent",marker=dict(line=dict(color=DARK,width=1)))
            st.plotly_chart(styled(fig,h=310),use_container_width=True)
        with r2:
            cd_=vcount(df["Category"],"Category")
            fig=px.bar(cd_,x="Category",y="Count",text="Count",color="Category",
                       color_discrete_sequence=[GOLD,RED,BLUE,GREEN],title="Category Distribution")
            fig.update_traces(textposition="outside",showlegend=False); fig.update_layout(xaxis_title="",showlegend=False)
            st.plotly_chart(styled(fig,h=310),use_container_width=True)
        if not enriched.empty:
            r3,r4=st.columns(2)
            with r3:
                fig=px.violin(enriched,x="Type",y="AvgDamage",color="Category",box=True,points="all",hover_name="name",
                              color_discrete_sequence=[GOLD,RED,BLUE],title="Damage Distribution by Type")
                fig.update_layout(showlegend=True,xaxis_title="")
                st.plotly_chart(styled(fig,h=360),use_container_width=True)
            with r4:
                sc_=enriched[enriched["Price_n"].notna()&enriched["Weight_n"].notna()]
                if not sc_.empty:
                    fig=px.scatter(sc_,x="Price_n",y="AvgDamage",size="Weight_n",color="Category",
                                   hover_name="name",trendline="ols",color_discrete_sequence=[GOLD,RED,BLUE,GREEN],
                                   labels={"Price_n":"Price","AvgDamage":"Avg Damage"},title="Price vs Damage")
                    st.plotly_chart(styled(fig,h=360),use_container_width=True)
            st.markdown("---")
            e2=wpn_full[wpn_full["AvgDamage"].notna()&wpn_full["Price_n"].notna()].copy()
            e2["Dmg/Oren"]=(e2["AvgDamage"]/e2["Price_n"].replace(0,np.nan)).round(4)
            e2["Dmg/Wgt"] =(e2["AvgDamage"]/e2["Weight_n"].replace(0,np.nan)).round(2)
            rk1,rk2,rk3=st.columns(3)
            with rk1:
                st.markdown("##### ⚔️ Highest Damage")
                st.dataframe(e2.nlargest(10,"AvgDamage")[["name","Type","AvgDamage","Category"]].reset_index(drop=True),use_container_width=True,hide_index=True)
            with rk2:
                st.markdown("##### 💰 Best Value")
                st.dataframe(e2.nlargest(10,"Dmg/Oren")[["name","Type","Dmg/Oren","AvgDamage","Price_n"]].reset_index(drop=True),use_container_width=True,hide_index=True)
            with rk3:
                st.markdown("##### ⚖️ Best Dmg/Weight")
                st.dataframe(e2.dropna(subset=["Dmg/Wgt"]).nlargest(10,"Dmg/Wgt")[["name","Type","Dmg/Wgt","AvgDamage","Weight_n"]].reset_index(drop=True),use_container_width=True,hide_index=True)

    with tab2:
        e3=enriched[enriched["Price_n"].notna()&enriched["Weight_n"].notna()]
        if not e3.empty:
            fig=px.scatter_3d(e3,x="AvgDamage",y="Price_n",z="Weight_n",color="Category",hover_name="name",
                              hover_data={"Type":True},color_discrete_sequence=[GOLD,RED,BLUE,GREEN],
                              labels={"AvgDamage":"Damage","Price_n":"Price","Weight_n":"Weight"},
                              title="3D — Damage × Price × Weight")
            fig.update_layout(height=520,scene=dict(bgcolor=PAPER,xaxis=dict(backgroundcolor=PAPER,gridcolor=BORDER),
                              yaxis=dict(backgroundcolor=PAPER,gridcolor=BORDER),zaxis=dict(backgroundcolor=PAPER,gridcolor=BORDER)))
            st.plotly_chart(styled(fig),use_container_width=True)
            st.markdown("---"); st.markdown("#### 📐 Parallel Coordinates — drag axes to reorder, brush to filter")
            fig=px.parallel_coordinates(e3,color="AvgDamage",dimensions=["AvgDamage","Price_n","Weight_n"],
                                        color_continuous_scale=GR,labels={"AvgDamage":"Damage","Price_n":"Price","Weight_n":"Weight"})
            fig.update_layout(height=400); st.plotly_chart(styled(fig),use_container_width=True)
        else: st.info("Not enough enriched data.")

    with tab3:
        st.markdown("#### ⚖️ Weapon Comparator — Radar + Side-by-Side")
        ecomp=wpn_full[wpn_full["AvgDamage"].notna()]["name"].sort_values().tolist()
        if len(ecomp)>=2:
            cc1,cc2=st.columns(2)
            sela=cc1.selectbox("Weapon A",ecomp,key="wca")
            selb=cc2.selectbox("Weapon B",ecomp,index=min(1,len(ecomp)-1),key="wcb")
            ra=wpn_full[wpn_full["name"]==sela].iloc[0]; rb=wpn_full[wpn_full["name"]==selb].iloc[0]
            sa,sb=wpn_scores(ra),wpn_scores(rb)
            cats=list(sa.keys()); va=[sa[c]for c in cats]; vb_=[sb[c]for c in cats]
            st.plotly_chart(radar(cats,va,vb_,sela,selb,"Weapon Comparison"),use_container_width=True)
            st.markdown("#### Side-by-Side Stats")
            rows=[]
            for lbl,k in [("Damage","Damage"),("Category","Category"),("Type","Type"),
                           ("Effects","Effects"),("Weight","Weight"),("Price","Price")]:
                va_r=str(ra.get(k,"—")); vb_r=str(rb.get(k,"—"))
                win=""
                if k=="Damage":
                    da,db=parse_avg(ra.get(k,0))or 0,parse_avg(rb.get(k,0))or 0
                    win=f"✅ {sela}" if da>db else(f"✅ {selb}" if db>da else "🤝 Tie")
                rows.append({"Stat":lbl,sela:va_r,selb:vb_r,"Winner":win})
            st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)

    with tab4:
        wgc1,wgc2=st.columns([3,1])
        wgs=wgc1.selectbox("Sort by",["name","Type","Category"],key="wgs")
        wga=wgc2.checkbox("↑ Asc",True,key="wga")
        gallery(df.sort_values(wgs,ascending=wga,na_position="last"),name_col="name",sub_col="Type",n_cols=5,page_size=25,key="wgal")

    with tab5:
        cols_w=["id","name","Type","Category","Damage","Effects","Weight","Price"]
        st.dataframe(df[[c for c in cols_w if c in df.columns]].fillna("—").reset_index(drop=True),use_container_width=True,hide_index=True)
        dl_csv(df,"⬇️ Download Weapons CSV","weapons_filtered.csv","wdl")

# ════════════════════════════════════════════════════════════════════════════
# ARMORS
# ════════════════════════════════════════════════════════════════════════════

elif page == "🛡️  Armors":
    prv=arm_full["AvgProt"].dropna(); pcv=arm_full["Price_n"].dropna()
    with st.sidebar:
        st.markdown("### Filters")
        as_=st.text_input("Name",key="afs"); at=st.multiselect("Body Slot",sorted(arm_full["Type"].dropna().unique()))
        ac=st.multiselect("Category",sorted(arm_full["Category"].dropna().unique()))
        prot_r=st.slider("Protection",float(prv.min()if not prv.empty else 0),float(prv.max()if not prv.empty else 300),
                          (float(prv.min()if not prv.empty else 0),float(prv.max()if not prv.empty else 300)),key="apr")
        prca_r=st.slider("Price",float(pcv.min()if not pcv.empty else 0),float(pcv.max()if not pcv.empty else 10000),
                          (float(pcv.min()if not pcv.empty else 0),float(pcv.max()if not pcv.empty else 10000)),key="aprc")

    df=arm_full.copy()
    if as_: df=df[df["name"].str.contains(as_,case=False,na=False)]
    if at: df=df[df["Type"].isin(at)]
    if ac: df=df[df["Category"].isin(ac)]
    df=df[(df["AvgProt"].isna()|df["AvgProt"].between(*prot_r))&(df["Price_n"].isna()|df["Price_n"].between(*prca_r))]
    ea=df[df["AvgProt"].notna()]

    st.title("🛡️ Armor Collection"); st.caption(f"**{len(df)}** / {len(armors)} pieces  ·  {len(ea)} with full stats")
    tab1,tab2,tab3,tab4,tab5=st.tabs(["📊 Stats","📐 3D & Parallel","🏗️ Set Builder","🖼️ Gallery","📋 Table"])

    with tab1:
        m1,m2,m3,m4=st.columns(4)
        m1.metric("Pieces",len(df)); m2.metric("Slots",df["Type"].nunique())
        m3.metric("Avg Prot",f"{ea['AvgProt'].mean():.0f}"if not ea.empty else "—")
        m4.metric("Avg Price",f"{df['Price_n'].mean():.0f}"if df["Price_n"].notna().any() else "—")
        st.markdown("---")
        r1,r2=st.columns(2)
        with r1:
            fig=px.pie(vcount(df["Type"],"Type"),values="Count",names="Type",hole=0.4,title="Slot Distribution",
                       color_discrete_sequence=px.colors.qualitative.Bold)
            fig.update_traces(textinfo="label+value+percent",marker=dict(line=dict(color=DARK,width=1)))
            st.plotly_chart(styled(fig,h=310),use_container_width=True)
        with r2:
            cd_a=vcount(df["Category"],"Category")
            fig=px.bar(cd_a,x="Category",y="Count",text="Count",color="Category",
                       color_discrete_sequence=[GOLD,RED,BLUE,GREEN],title="Category Distribution")
            fig.update_traces(textposition="outside",showlegend=False); fig.update_layout(xaxis_title="",showlegend=False)
            st.plotly_chart(styled(fig,h=310),use_container_width=True)
        if not ea.empty:
            r3,r4=st.columns(2)
            with r3:
                fig=px.violin(ea,x="Type",y="AvgProt",color="Category",box=True,points="all",hover_name="name",
                              color_discrete_sequence=px.colors.qualitative.Bold,title="Protection by Slot")
                fig.update_layout(showlegend=True,xaxis_title="",xaxis_tickangle=-20)
                st.plotly_chart(styled(fig,h=380),use_container_width=True)
            with r4:
                sc_a=ea[ea["Price_n"].notna()]
                if not sc_a.empty:
                    fig=px.scatter(sc_a,x="Price_n",y="AvgProt",size=sc_a["Weight_n"].fillna(5),color="Category",
                                   hover_name="name",trendline="ols",color_discrete_sequence=[GOLD,RED,BLUE,GREEN],
                                   labels={"Price_n":"Price","AvgProt":"Protection"},title="Price vs Protection")
                    st.plotly_chart(styled(fig,h=380),use_container_width=True)
            st.markdown("---")
            ea2=arm_full[arm_full["AvgProt"].notna()&arm_full["Price_n"].notna()].copy()
            ea2["P/Oren"] =(ea2["AvgProt"]/ea2["Price_n"].replace(0,np.nan)).round(4)
            ea2["P/Wgt"]  =(ea2["AvgProt"]/ea2["Weight_n"].replace(0,np.nan)).round(2)
            rk1,rk2,rk3=st.columns(3)
            with rk1:
                st.markdown("##### 🛡️ Highest Protection")
                st.dataframe(ea2.nlargest(10,"AvgProt")[["name","Type","AvgProt","Category"]].reset_index(drop=True),use_container_width=True,hide_index=True)
            with rk2:
                st.markdown("##### 💰 Best Value")
                st.dataframe(ea2.nlargest(10,"P/Oren")[["name","Type","P/Oren","AvgProt","Price_n"]].reset_index(drop=True),use_container_width=True,hide_index=True)
            with rk3:
                st.markdown("##### ⚖️ Best P/Weight")
                st.dataframe(ea2.dropna(subset=["P/Wgt"]).nlargest(10,"P/Wgt")[["name","Type","P/Wgt","AvgProt","Weight_n"]].reset_index(drop=True),use_container_width=True,hide_index=True)

    with tab2:
        e3a=ea[ea["Price_n"].notna()&ea["Weight_n"].notna()]
        if not e3a.empty:
            fig=px.scatter_3d(e3a,x="AvgProt",y="Price_n",z="Weight_n",color="Category",hover_name="name",
                              hover_data={"Type":True},color_discrete_sequence=[GOLD,RED,BLUE,GREEN],
                              labels={"AvgProt":"Protection","Price_n":"Price","Weight_n":"Weight"},
                              title="3D — Protection × Price × Weight")
            fig.update_layout(height=520,scene=dict(bgcolor=PAPER,xaxis=dict(backgroundcolor=PAPER,gridcolor=BORDER),
                              yaxis=dict(backgroundcolor=PAPER,gridcolor=BORDER),zaxis=dict(backgroundcolor=PAPER,gridcolor=BORDER)))
            st.plotly_chart(styled(fig),use_container_width=True)
            st.markdown("---"); st.markdown("#### 📐 Parallel Coordinates")
            fig=px.parallel_coordinates(e3a,color="AvgProt",dimensions=["AvgProt","Price_n","Weight_n"],
                                        color_continuous_scale=GR2,labels={"AvgProt":"Protection","Price_n":"Price","Weight_n":"Weight"})
            fig.update_layout(height=400); st.plotly_chart(styled(fig),use_container_width=True)

    with tab3:
        st.markdown("### 🏗️ Witcher Loadout Builder")
        st.caption("Pick gear for each slot — see live totals and set bonus detection")
        SLOTS=[("Chest","Chest"),("Boots","Boots"),("Trousers","Trousers"),("Gauntlets","Gauntlets")]
        slot_ch={}
        for col_,(lbl,typ) in zip(st.columns(4),SLOTS):
            # Only show armors that have actual stat data (Protection not NaN)
            opts=["— None —"]+arm_full[arm_full["AvgProt"].notna()&(arm_full["Type"]==typ)]["name"].dropna().sort_values().tolist()
            slot_ch[lbl]=col_.selectbox(lbl,opts,key=f"slot_{lbl}")
        wep_c=st.columns(3)
        slot_ch["Steel Sword"] =wep_c[0].selectbox("Steel Sword", ["— None —"]+wpn_full[wpn_full["Type"].str.contains("Steel",na=False)]["name"].sort_values().tolist(),key="slot_steel")
        slot_ch["Silver Sword"]=wep_c[1].selectbox("Silver Sword",["— None —"]+wpn_full[wpn_full["Type"].str.contains("Silver",na=False)]["name"].sort_values().tolist(),key="slot_silver")
        slot_ch["Crossbow"]    =wep_c[2].selectbox("Crossbow",    ["— None —"]+wpn_full[wpn_full["Type"].str.contains("Crossbow",na=False)]["name"].sort_values().tolist(),key="slot_xbow")
        st.markdown("---")
        tot_p=tot_w=tot_c=tot_d=0.0; chosen=[]
        for lbl,ch in slot_ch.items():
            if ch=="— None —": continue
            ra=arm_full[arm_full["name"]==ch]; rw=wpn_full[wpn_full["name"]==ch]
            if not ra.empty:
                r=ra.iloc[0]
                tot_p+=_safe(parse_avg(r.get("Protection","")))
                tot_w+=_safe(r.get("Weight_n",0)); tot_c+=_safe(r.get("Price_n",0)); chosen.append(ch)
            elif not rw.empty:
                r=rw.iloc[0]
                tot_d+=_safe(parse_avg(r.get("Damage","")))
                tot_w+=_safe(r.get("Weight_n",0)); tot_c+=_safe(r.get("Price_n",0)); chosen.append(ch)
        r1,r2,r3,r4=st.columns(4)
        r1.metric("🛡️ Total Protection",f"{tot_p:.0f}"); r2.metric("⚔️ Main Damage",f"{tot_d:.0f}")
        r3.metric("⚖️ Total Weight",f"{tot_w:.1f}"); r4.metric("💰 Total Cost",f"{int(tot_c):,} Oren")
        st.markdown("#### 🐺 Set Bonus Detection")
        for sn,pat in WITCHER_SETS.items():
            m_=[p for p in chosen if re.search(pat,p,re.IGNORECASE)]
            pct=int(100*len(m_)/4) if m_ else 0
            bon=("🟢 Full bonus!" if len(m_)>=4 else "🟡 Partial bonus" if len(m_)>=3 else "")
            cols_=st.columns([3,1]); cols_[0].markdown(f"**{sn}**: {len(m_)}/4 pieces  {bon}"); cols_[1].progress(pct)
        if tot_p+tot_d>0:
            rc=["Protection","Damage","Mobility","Efficiency","Completeness"]
            rv=[min(100,100*tot_p/(A_PROT_MAX*4)),min(100,100*tot_d/W_DMG_MAX),
                100-min(100,100*tot_w/50),100-min(100,100*tot_c/20000),min(100,len(chosen)/7*100)]
            fig=go.Figure(go.Scatterpolar(r=rv+[rv[0]],theta=rc+[rc[0]],fill="toself",
                          line_color=GOLD,fillcolor=GOLD_A,name="Loadout"))
            fig.update_layout(**BASE_THEME,height=360,
                              polar=dict(bgcolor=PAPER,radialaxis=dict(visible=True,range=[0,100],tickfont=dict(color=TEXT),gridcolor=BORDER),
                                         angularaxis=dict(color=TEXT,gridcolor=BORDER)))
            st.plotly_chart(fig,use_container_width=True)

    with tab4:
        agc1,agc2=st.columns([3,1])
        ags=agc1.selectbox("Sort by",["name","Type","Category"],key="ags")
        aga=agc2.checkbox("↑ Asc",True,key="aga")
        gallery(df.sort_values(ags,ascending=aga,na_position="last"),name_col="name",sub_col="Type",n_cols=5,page_size=25,key="agal")

    with tab5:
        cols_a=["id","name","Type","Category","Protection","Effects","Weight","Price"]
        st.dataframe(df[[c for c in cols_a if c in df.columns]].fillna("—").reset_index(drop=True),use_container_width=True,hide_index=True)
        dl_csv(df,"⬇️ Download Armors CSV","armors_filtered.csv","adl")

# ════════════════════════════════════════════════════════════════════════════
# SMART TOOLKIT
# ════════════════════════════════════════════════════════════════════════════

elif page == "🔮  Smart Toolkit":
    st.title("🔮 Smart Toolkit")
    st.caption("Budget optimizer · Location hunter · Cross-universe analysis · Advanced statistics")
    tab1,tab2,tab3,tab4=st.tabs(["💰 Budget Optimizer","🗺️ Location Hunter","🌍 Cross-Universe","📊 Advanced Stats"])

    with tab1:
        st.markdown("### 💰 Budget Gear Optimizer")
        ew=wpn_full[wpn_full["AvgDamage"].notna()&wpn_full["Price_n"].notna()&wpn_full["Price_n"]>0].copy()
        ea_=arm_full[arm_full["AvgProt"].notna()  &arm_full["Price_n"].notna() &arm_full["Price_n"]>0].copy()
        all_p=pd.concat([ew["Price_n"],ea_["Price_n"]]).dropna()
        # Always start at 0 so min < max is guaranteed regardless of data
        min_b = 0
        max_b = max(101, int(all_p.max()) if not all_p.empty else 10000)
        # Default: enough to buy at least a decent weapon + some armor
        cheap_wpn = int(ew["Price_n"].min()) if not ew.empty else 500
        cheap_arm = int(ea_["Price_n"].min()) if not ea_.empty else 200
        default_b = min(max_b, max(cheap_wpn + cheap_arm * 2, max_b // 3))
        step_b = max(1, (max_b - min_b) // 100)

        c1,c2=st.columns([2,1])
        budget=c1.slider("💰 Available Orens", min_b, max_b, default_b, step=step_b, key="bsl")

        # Info row: cheapest items by category
        info_cols=st.columns(4)
        for col_,(lbl_,df__,stat_) in zip(info_cols,[
            ("⚔️ Cheapest Steel",ew[ew["Type"].str.contains("Steel",na=False)],"AvgDamage"),
            ("🗡️ Cheapest Silver",ew[ew["Type"].str.contains("Silver",na=False)],"AvgDamage"),
            ("🛡️ Cheapest Armor",ea_,"AvgProt"),("💰 Most Expensive",ew,"AvgDamage")]):
            if not df__.empty:
                r_=(df__.nsmallest(1,"Price_n") if "Cheapest" in lbl_ else df__.nlargest(1,"Price_n")).iloc[0]
                col_.metric(lbl_,f"{int(r_['Price_n']):,} ☽",r_["name"])
        st.markdown("---")

        inc_s=c2.checkbox("Steel Sword",True,key="inc_s"); inc_si=c2.checkbox("Silver Sword",True,key="inc_si")
        inc_a=c2.checkbox("Armor Pieces",True,key="inc_a")
        rem=budget; chosen_b=[]
        def best_b(df_,typ,stat,bgt):
            sub=df_[df_["Type"].str.contains(typ,na=False)&(df_["Price_n"]<=bgt)]
            if sub.empty: return None,0.0
            best=sub.nlargest(1,stat).iloc[0]; return best,float(best["Price_n"])
        if inc_s:
            it,co=best_b(ew,"Steel","AvgDamage",rem)
            if it is not None: chosen_b.append(("⚔️ Steel Sword",it,co)); rem-=co
        if inc_si:
            it,co=best_b(ew,"Silver","AvgDamage",rem)
            if it is not None: chosen_b.append(("🗡️ Silver Sword",it,co)); rem-=co
        if inc_a:
            for sl_,ic_ in [("Chest","🛡️"),("Boots","👢"),("Trousers","👖"),("Gauntlets","🥊")]:
                it,co=best_b(ea_,sl_,"AvgProt",rem)
                if it is not None: chosen_b.append((f"{ic_} {sl_}",it,co)); rem-=co
        if chosen_b:
            st.success(f"Optimal loadout within **{budget:,} Orens** · Spent: {budget-rem:,} · Remaining: {rem:,}")
            rows_b=[{"Slot":s,
                      "Item":r["name"],
                      "Stat":f"{_safe(r.get('AvgDamage',None)) or _safe(r.get('AvgProt',0)):.0f}",
                      "Cost":f"{c:,.0f} ☽"}
                    for s,r,c in chosen_b]
            st.dataframe(pd.DataFrame(rows_b),use_container_width=True,hide_index=True)
            img_c=st.columns(len(chosen_b))
            for col_,(lbl_,row_,_) in zip(img_c,chosen_b):
                img=open_img(row_["local_image_path"])
                if img:
                    col_.image(img,caption=f"{lbl_}\n{row_['name']}",use_container_width=True)
                else:
                    col_.markdown(f"**{row_['name']}**")
        else: st.warning("Budget too low or no matching items.")

    with tab2:
        st.markdown("### 🗺️ Location Hunter")
        all_locs=sorted(LOC_MAP.keys())
        if all_locs:
            sel_loc=st.selectbox("Location",all_locs,key="loc_sel")
            loc_df=monsters[monsters["name"].isin(LOC_MAP.get(sel_loc,[]))].copy()
            lc1,lc2,lc3=st.columns(3)
            lc1.metric("Monsters Found",len(loc_df)); lc2.metric("Classes",loc_df["Class"].nunique())
            lc3.metric("Avg Threat",f"{loc_df['Difficulty'].mean():.0f}/100" if not loc_df.empty else "—")
            if not loc_df.empty:
                r1,r2=st.columns([1,2])
                with r1:
                    fig=px.pie(vcount(loc_df["Class"],"Class"),values="Count",names="Class",hole=0.4,
                               color_discrete_sequence=px.colors.qualitative.Set3)
                    fig.update_traces(textinfo="label+value"); st.plotly_chart(styled(fig,h=280),use_container_width=True)
                with r2:
                    fig=px.bar(loc_df.sort_values("Difficulty",ascending=False),x="name",y="Difficulty",
                               color="Class",color_discrete_sequence=px.colors.qualitative.Set3,
                               hover_name="name",text="Difficulty",labels={"name":"","Difficulty":"Threat"})
                    fig.update_traces(textposition="outside"); fig.update_layout(showlegend=True,xaxis_tickangle=-35)
                    st.plotly_chart(styled(fig,h=280),use_container_width=True)
                av=[v.strip() for s in loc_df["VulnerableTo"].dropna() for v in str(s).split(",") if v.strip()]
                top6=[v for v,_ in Counter(av).most_common(6)]
                st.markdown(f"---\n#### 🎒 Recommended Preparation for **{sel_loc}**")
                pcs=st.columns(3)
                for i,v in enumerate(top6):
                    pcs[i%3].markdown(f"✅ **{v}**  \n{PREP.get(v,v)}")
                st.markdown("---")
                gallery(loc_df,name_col="name",sub_col="Class",n_cols=5,page_size=15,key="loc_gal")
        else: st.info("No location data available.")

    with tab3:
        st.markdown("### 🌍 Cross-Universe Analysis")
        # Characters × Monsters by keyword overlap
        keywords=["skellige","velen","novigrad","toussaint","temeria","nilfgaard","cintra","kaedwen"]
        krows=[]
        for kw in keywords:
            nc=chars["Nationality"].str.contains(kw,case=False,na=False).sum()
            nm=monsters["Occurrence"].str.contains(kw,case=False,na=False).sum()
            if nc+nm>0: krows.append({"Region":kw.title(),"Characters":int(nc),"Monsters":int(nm)})
        if krows:
            kdf=pd.DataFrame(krows)
            fig=px.bar(kdf,x="Region",y=["Characters","Monsters"],barmode="group",
                       color_discrete_sequence=[GOLD,RED],title="Characters vs Monsters per Region")
            fig.update_layout(xaxis_title="",legend_title="")
            st.plotly_chart(styled(fig,h=380),use_container_width=True)
        st.markdown("---")
        # Region tier monster class breakdown
        tier_class=[]
        for loc,ms in LOC_MAP.items():
            tier=("Skellige" if "skellige" in loc.lower() else
                  "Velen/Novigrad" if any(x in loc.lower() for x in["velen","novigrad","oxenfurt"]) else
                  "Toussaint" if "toussaint" in loc.lower() else
                  "White Orchard" if "white" in loc.lower() else "Other")
            sub=monsters[monsters["name"].isin(ms)]
            for cls,cnt in sub["Class"].value_counts().items():
                tier_class.append({"Region":tier,"Class":str(cls),"Count":int(cnt)})
        if tier_class:
            tc=pd.DataFrame(tier_class)
            fig=px.bar(tc,x="Region",y="Count",color="Class",barmode="group",
                       color_discrete_sequence=px.colors.qualitative.Set3,
                       title="Monster Classes per World Region")
            fig.update_layout(xaxis_title="",legend=dict(font=dict(size=10)))
            st.plotly_chart(styled(fig,h=420),use_container_width=True)
        st.markdown("---"); st.markdown("#### Nationality × Profession of Characters")
        np_crs=chars.groupby(["Nationality","Profession"]).size().reset_index(name="Count")
        np_crs=np_crs[np_crs["Nationality"].notna()&np_crs["Profession"].notna()]
        if not np_crs.empty:
            fig=px.density_heatmap(np_crs,x="Profession",y="Nationality",z="Count",
                                   color_continuous_scale=GR,title="Character Nationality × Profession Matrix")
            fig.update_layout(xaxis_tickangle=-30,coloraxis_showscale=True,height=480)
            st.plotly_chart(styled(fig),use_container_width=True)

    with tab4:
        st.markdown("### 📊 Advanced Statistical Dashboard")
        ew2=wpn_full[wpn_full["AvgDamage"].notna()&wpn_full["Price_n"].notna()].copy()
        ea2=arm_full[arm_full["AvgProt"].notna()  &arm_full["Price_n"].notna()].copy()
        c1,c2=st.columns(2)
        with c1:
            if not ew2.empty:
                corr=ew2[["AvgDamage","Price_n","Weight_n"]].dropna().corr().round(3)
                fig=px.imshow(corr,color_continuous_scale=GR,text_auto=True,aspect="auto",title="Weapon Stats Correlation")
                fig.update_layout(height=300,coloraxis_showscale=True)
                st.plotly_chart(styled(fig),use_container_width=True)
        with c2:
            if not ea2.empty:
                corr2=ea2[["AvgProt","Price_n","Weight_n"]].dropna().corr().round(3)
                fig=px.imshow(corr2,color_continuous_scale=GR2,text_auto=True,aspect="auto",title="Armor Stats Correlation")
                fig.update_layout(height=300,coloraxis_showscale=True)
                st.plotly_chart(styled(fig),use_container_width=True)
        st.markdown("---"); st.markdown("#### Weapon Scatter Matrix")
        if not ew2.empty:
            sm=ew2[["AvgDamage","Price_n","Weight_n","Category"]].dropna()
            if not sm.empty:
                fig=px.scatter_matrix(sm,dimensions=["AvgDamage","Price_n","Weight_n"],color="Category",
                                      color_discrete_sequence=[GOLD,RED,BLUE,GREEN],
                                      labels={"AvgDamage":"Damage","Price_n":"Price","Weight_n":"Weight"},
                                      title="Weapons Scatter Matrix")
                fig.update_traces(diagonal_visible=True,showupperhalf=False)
                fig.update_layout(height=500); st.plotly_chart(styled(fig),use_container_width=True)
        st.markdown("---"); st.markdown("#### Descriptive Statistics")
        tabs_=st.tabs(["Weapons","Armors","Monsters"])
        with tabs_[0]: st.dataframe(ew2[["AvgDamage","Price_n","Weight_n"]].describe().round(2),use_container_width=True)
        with tabs_[1]: st.dataframe(ea2[["AvgProt","Price_n","Weight_n"]].describe().round(2),use_container_width=True)
        with tabs_[2]: st.dataframe(monsters[["Difficulty"]].describe().round(2),use_container_width=True)
