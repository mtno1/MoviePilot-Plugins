"""插件页面的 Vuetify JSON 构建：配置表单与详情页。

视觉按设计稿「方案A GitHub 式」落地（2026-12-09）：固定浅色配色、顶部下划线页签、
白卡面板 + 面板头、KPI 行、表格化双流（方案 3：操作记录 + CD2 通知各一张表）。
所有选择器限定在 .cd2strm-page / .cd2strm-form 内，不触碰宿主命名空间。
"""

from __future__ import annotations

import dataclasses
from datetime import date as _date
from typing import Any, Dict, List, Optional, Tuple

from .rules import (
    default_config,
    humanize_error,
    DEFAULT_LINK_EXTS,
    MAX_MIRROR_RULES,
    MAX_ORGANIZE_RULES,
    DEFAULT_METADATA_EXTS,
    DEFAULT_STRM_TEMPLATE,
    MAX_GLOBAL_EXCLUDES,
    MAX_RULES,
    MirrorRule,
    OrganizeRule,
    SyncRule,
    has_nested_target,
    mirror_field_names,
    mirror_key,
    organize_field_names,
    organize_key,
    rule_field_names,
    rule_key,
)

# 下拉选项
METADATA_MODES = [
    {"title": "本地模式（从挂载盘复制）", "value": "local"},
    {"title": "云端模式（经 API 下载）", "value": "cloud"},
]
LINK_MODES = [
    {"title": "strm", "value": "strm"},
    {"title": "symlink", "value": "symlink"},
]
STRM_MODES = [
    {"title": "cloud（云端直链）", "value": "cloud"},
    {"title": "local（挂载路径）", "value": "local"},
]
PROCESS_MODES = [
    {"title": "精确（按通知处理，推荐）", "value": "precise"},
    {"title": "目录扫描（整目录比对）", "value": "scan"},
]
MOUNT_TYPES = [
    {"title": "cd2", "value": "cd2"},
]

# 方案A 固定浅色配色（不随宿主明暗切换）
INK = "#1f2328"
MUT = "#59636e"
FAINT = "#818b96"
OK = "#1a7f37"
BAD = "#cf222e"
WARN = "#9a6700"
LINK = "#0969da"
SURFACE = "#fff"
LINE = "#eef1f4"
BORDER = "#d1d9e0"
BOX_BORDER = "#e8ebf0"
HEAD_BG = "#fafbfc"
SOFT_BG = "#f6f8fa"

# 通知合并：整组最大跨度（秒），避免把同一目录里隔了很久的操作也并成一组
MERGE_SPAN_LIMIT = 300
# 通知与操作记录配对时允许的时间错位（秒）：批处理里两边往往交错发生
PAIR_SLACK = 60
# 日志时间戳只到 MM-DD：超过这个秒数就算「未来」，判定为上一年的记录（跨年兜底）
_FUTURE_SKEW_SECONDS = 259200

# 合并时间窗的可选值（与 rules.NOTIFY_MERGE_WINDOWS 保持一致）
MERGE_WINDOW_ITEMS = [
    {"title": "10 秒", "value": "10"},
    {"title": "30 秒（默认）", "value": "30"},
    {"title": "60 秒", "value": "60"},
    {"title": "300 秒", "value": "300"},
]


def _text_node(
    value: str, css: str = "", style: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """构造一个纯文本 span。"""
    props: Dict[str, Any] = {}
    if css:
        props["class"] = css
    if style:
        props["style"] = style
    return {"component": "span", "props": props, "text": value}


# 详情页受控样式：全部限定在 .cd2strm-page 内。
PAGE_CSS = """
.cd2strm-page{font:14px/1.45 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif;color:#1f2328;
background:#edf0f4;background-image:radial-gradient(48vw 30vw at 90% -8%,#e2e8f1,transparent 60%),radial-gradient(42vw 28vw at -8% 0%,#e6ebf3,transparent 55%);
margin:-16px -16px 0;padding:0 26px 28px;letter-spacing:normal;-webkit-font-smoothing:antialiased}
.cd2strm-page,.cd2strm-page *,.cd2strm-page *::before,.cd2strm-page *::after{box-sizing:border-box}
.cd2strm-page .mono{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:12px}
.cd2strm-page a{color:#0969da;text-decoration:none}
.cd2strm-page ::selection{background:#b6d8f5}
/* 顶部：品牌 + 下划线页签（GitHub 式，全宽白栏 + 阴影） */
.cd2strm-page .cd2strm-top{background:#fff;border-bottom:1px solid #e6e9ee;box-shadow:0 8px 24px -18px rgba(31,35,40,.4);
display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:0 -26px;padding:0 26px}
.cd2strm-page .cd2strm-brand{font-weight:700;font-size:15px;padding:9px 0}
.cd2strm-page .cd2strm-brand small{font-weight:400;color:#59636e;font-size:11px;margin-left:8px}
.cd2strm-page .cd2strm-tabs{display:flex;gap:2px;margin-left:auto;flex-wrap:wrap}
.cd2strm-page .cd2strm-tab{padding:8px 12px;font-size:13px;color:#59636e;border-bottom:2px solid transparent;cursor:pointer}
.cd2strm-page .cd2strm-tab:hover{color:#1f2328}
.cd2strm-page .cd2strm-tab.on{color:#1f2328;font-weight:600;border-bottom-color:#fd8c73}
.cd2strm-page .v-btn.cd2strm-tab{height:auto;min-height:0;border-radius:0;padding:8px 12px;font-size:13px;
font-weight:400;letter-spacing:0;text-transform:none;color:#59636e;background:transparent;
border-bottom:2px solid transparent;box-shadow:none;text-decoration:none}
.cd2strm-page .v-btn.cd2strm-tab .v-btn__overlay{opacity:0}
.cd2strm-page .v-btn.cd2strm-tab .v-btn__content{font-size:13px;letter-spacing:0}
.cd2strm-page .v-btn.cd2strm-tab:hover{color:#1f2328;background:transparent}
.cd2strm-page .v-btn.cd2strm-tab.on{color:#1f2328;font-weight:600;border-bottom-color:#fd8c73}
/* 子标题栏（居中 1220） */
.cd2strm-page .cd2strm-subbar{max-width:1220px;margin:0 auto;padding:14px 0 0;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.cd2strm-page .cd2strm-subbar h1{font-size:20px;margin:0;font-weight:700;letter-spacing:-.01em}
.cd2strm-page .cd2strm-subbar .sp{flex:1}
.cd2strm-page .cd2strm-meta{font-size:12px;color:#59636e}
/* 按钮：GitHub 式描边小按钮（.btn.sm：2px 8px / 11px） */
.cd2strm-page .cd2strm-btn{display:inline-flex;align-items:center;gap:6px;border:1px solid #d1d9e0;background:#f6f8fa;border-radius:6px;padding:2px 8px;font-size:11px;font-weight:600;color:#1f2328;cursor:pointer;line-height:18px}
.cd2strm-page .cd2strm-btn:hover{background:#eef1f4;border-color:#afb8c1}
.cd2strm-page .cd2strm-btn.pri{background:#1f883d;border-color:#1f883d;color:#fff}
.cd2strm-page .cd2strm-btn.pri:hover{background:#1a7f37}
.cd2strm-page .cd2strm-btn.dan{color:#cf222e}
.cd2strm-page .cd2strm-btn.dan:hover{background:#ffebe9;border-color:#cf222e}
.cd2strm-page .cd2strm-btn.armed{background:#ffebe9;border-color:#cf222e;color:#cf222e;border-style:dashed}
/* VBtn 版按钮（详情页接口按钮）:抹掉 Vuetify 视觉,套 GitHub 描边样式；color 用 !important 压住 Vuetify plain 变体的主题色 */
.cd2strm-page .v-btn.cd2strm-btn,.cd2strm-page .v-btn.cd2strm-pg{height:auto;min-height:0;border-radius:6px;
padding:2px 8px;font-size:11px;font-weight:600;letter-spacing:0;text-transform:none;background:#f6f8fa!important;
color:#1f2328!important;border:1px solid #d1d9e0;box-shadow:none;text-decoration:none;line-height:18px}
.cd2strm-page .v-btn.cd2strm-btn .v-btn__content,.cd2strm-page .v-btn.cd2strm-pg .v-btn__content{font-size:11px;font-weight:600;letter-spacing:0;line-height:18px;color:inherit}
.cd2strm-page .v-btn.cd2strm-btn:hover,.cd2strm-page .v-btn.cd2strm-pg:hover{background:#eef1f4!important;border-color:#afb8c1}
.cd2strm-page .v-btn.cd2strm-btn .v-btn__overlay,.cd2strm-page .v-btn.cd2strm-pg .v-btn__overlay{opacity:0}
.cd2strm-page .v-btn.cd2strm-btn.pri{background:#1f883d!important;border-color:#1f883d;color:#fff!important}
.cd2strm-page .v-btn.cd2strm-btn.pri:hover{background:#1a7f37!important}
.cd2strm-page .v-btn.cd2strm-btn.dan{color:#cf222e!important}
.cd2strm-page .v-btn.cd2strm-btn.dan:hover{background:#ffebe9!important;border-color:#cf222e}
.cd2strm-page .v-btn.cd2strm-btn.armed{background:#ffebe9!important;border-color:#cf222e;color:#cf222e!important;border-style:dashed}
.cd2strm-page .v-btn.cd2strm-pg.on{background:#0969da!important;color:#fff!important;border-color:#0969da}
.cd2strm-page .v-btn.cd2strm-btn.dan{color:#cf222e}
.cd2strm-page .v-btn.cd2strm-btn.dan:hover{background:#ffebe9;border-color:#cf222e}
.cd2strm-page .v-btn.cd2strm-btn.armed{background:#ffebe9;border-color:#cf222e;color:#cf222e;border-style:dashed}
.cd2strm-page .v-btn.cd2strm-pg{padding:1px 8px;font-size:12px}
.cd2strm-page .v-btn.cd2strm-pg.on{background:#0969da;border-color:#0969da;color:#fff;font-weight:600}
/* 标签：灰底文字 + 状态圆点 */
.cd2strm-page .cd2strm-lbl{display:inline-flex;align-items:center;gap:5px;border:1px solid #d1d9e0;background:#eff2f5;border-radius:999px;padding:0 8px;font-size:11.5px;font-weight:600;color:#59636e}
.cd2strm-page .cd2strm-lbl .dt{width:7px;height:7px;border-radius:50%;background:#818b96}
.cd2strm-page .cd2strm-lbl .dt.ok{background:#1a7f37}.cd2strm-page .cd2strm-lbl .dt.bad{background:#cf222e}.cd2strm-page .cd2strm-lbl .dt.warn{background:#9a6700}.cd2strm-page .cd2strm-lbl .dt.off{background:#d1d9e0}
.cd2strm-page .cd2strm-lbl:has(.dt.ok){background:#f6ffed;color:#389e0d;border-color:#b7eb8f}
.cd2strm-page .cd2strm-lbl:has(.dt.warn){background:#fffbe6;color:#d48806;border-color:#ffe58f}
.cd2strm-page .cd2strm-lbl:has(.dt.bad){background:#fff1f0;color:#cf1322;border-color:#ffccc7}
.cd2strm-page .txt-ok{color:#1a7f37}.cd2strm-page .txt-bad{color:#cf222e}.cd2strm-page .txt-mut{color:#59636e}
/* 面板（悬浮卡片：阴影 + hover 抬升 + 居中 1220） */
.cd2strm-page .cd2strm-box{background:#fff;border:1px solid #e8ebf0;border-radius:12px;margin:0 auto 16px;max-width:1220px;overflow:hidden;
box-shadow:0 1px 2px rgba(31,35,40,.05),0 14px 34px -18px rgba(31,35,40,.35);
transition:transform .22s cubic-bezier(.2,.8,.2,1),box-shadow .22s}
.cd2strm-page .cd2strm-box:hover{transform:translateY(-2px);box-shadow:0 2px 5px rgba(31,35,40,.07),0 22px 46px -20px rgba(31,35,40,.45)}
.cd2strm-page .cd2strm-box-hd{display:flex;align-items:center;gap:10px;padding:11px 16px;background:#fafbfc;border-bottom:1px solid #e8ebf0;flex-wrap:wrap}
.cd2strm-page .cd2strm-box-hd b{font-size:14.5px;font-weight:650}
.cd2strm-page .cd2strm-box-hd .sp{flex:1}
.cd2strm-page .cd2strm-box-hd .r{font-size:12px;color:#59636e}
.cd2strm-page .cd2strm-box-bd{padding:14px}
.cd2strm-page .cd2strm-box-bd.p0{padding:0}
/* 折叠面板（目录组，悬浮卡片；展开=focus 强调） */
.cd2strm-page details.cd2strm-fold{background:#fff;border:1px solid #e8ebf0;border-radius:12px;margin:0 auto 16px;max-width:1220px;overflow:hidden;
box-shadow:0 1px 2px rgba(31,35,40,.05),0 14px 34px -18px rgba(31,35,40,.35);
transition:transform .22s cubic-bezier(.2,.8,.2,1),box-shadow .22s}
.cd2strm-page details.cd2strm-fold:hover{transform:translateY(-2px);box-shadow:0 2px 5px rgba(31,35,40,.07),0 22px 46px -20px rgba(31,35,40,.45)}
.cd2strm-page details.cd2strm-fold[open]{box-shadow:0 2px 4px rgba(31,35,40,.06),0 28px 58px -24px rgba(31,35,40,.55)}
.cd2strm-page details.cd2strm-fold[open]:hover{box-shadow:0 3px 6px rgba(31,35,40,.08),0 34px 64px -24px rgba(31,35,40,.6)}
.cd2strm-page details.cd2strm-fold[open]>summary{background:#f0f5fb}
.cd2strm-page details.cd2strm-fold[open] .cd2strm-kpi b{font-size:clamp(16px,2.4vw,21px)}
.cd2strm-page details.cd2strm-fold>summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:10px;padding:11px 16px;background:#fafbfc;border-bottom:1px solid #e8ebf0;flex-wrap:wrap;transition:background .2s}
.cd2strm-page details.cd2strm-fold:not([open])>summary{border-bottom:0}
.cd2strm-page details.cd2strm-fold>summary::-webkit-details-marker{display:none}
.cd2strm-page details.cd2strm-fold>summary .ar{display:inline-block;width:14px;color:#818b96;font-size:11px;transition:transform .15s}
.cd2strm-page details.cd2strm-fold[open]>summary .ar{transform:rotate(90deg)}
.cd2strm-page details.cd2strm-fold>summary b{font-size:14.5px;font-weight:650}
.cd2strm-page details.cd2strm-fold>summary .sp{flex:1}
.cd2strm-page details.cd2strm-fold>summary .r{font-size:12px;color:#59636e}
/* 表格（div 网格伪表格） */
.cd2strm-page .cd2strm-table{font-size:13px}
.cd2strm-page .cd2strm-tr:last-child{border-bottom:0}
.cd2strm-page .cd2strm-tr:not(.th):hover{background:#f6f8fa}
.cd2strm-page .path{font-family:ui-monospace,Consolas,monospace;font-size:11.5px;color:#1f2328;word-break:break-all}
.cd2strm-page .sub{font-size:11.5px;color:#818b96}
.cd2strm-page .tcell{font-family:ui-monospace,Consolas,monospace;font-size:11.5px;color:#59636e;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
/* KPI 行 */
.cd2strm-page .cd2strm-kpis{display:grid;grid-template-columns:repeat(8,1fr);border-bottom:1px solid #eef1f4}
.cd2strm-page .cd2strm-kpi{padding:10px 14px;border-right:1px solid #eef1f4;min-width:0;overflow:hidden}
.cd2strm-page .cd2strm-kpi:last-child{border-right:0}
.cd2strm-page .cd2strm-kpi span{display:block;font-size:11px;color:#59636e;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.cd2strm-page .cd2strm-kpi b{font-size:clamp(15px,2.2vw,19px);font-weight:650;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
/* 进度条 */
.cd2strm-page .cd2strm-prog{height:6px;background:#eef1f4;border-radius:99px;overflow:hidden}
.cd2strm-page .cd2strm-prog i{display:block;height:100%;width:100%;background:#1677ff;border-radius:99px;animation:cd2strm-run 1.2s ease-in-out infinite}
@keyframes cd2strm-run{0%{opacity:.55}50%{opacity:1}100%{opacity:.55}}
/* 分页条 */
.cd2strm-page .cd2strm-pgr{display:flex;gap:6px;align-items:center;justify-content:flex-end;padding:8px 14px;font-size:12px;color:#59636e;border-top:1px solid #eef1f4;background:#f6f8fa;flex-wrap:wrap}
.cd2strm-page .cd2strm-pg{border:1px solid #d1d9e0;background:#fff;border-radius:6px;padding:1px 8px;font-size:12px;color:#1f2328;cursor:pointer}
.cd2strm-page .cd2strm-pg.on{background:#0969da;border-color:#0969da;color:#fff;font-weight:600}
.cd2strm-page .cd2strm-empty{padding:22px;text-align:center;color:#818b96;font-size:12.5px}
/* 类型小徽标 */
.cd2strm-page .k{display:inline-flex;align-items:center;border-radius:4px;padding:0 7px;font-size:10.5px;font-weight:600;white-space:nowrap}
.cd2strm-page .k.new{background:#f6ffed;color:#389e0d;border:1px solid #b7eb8f}
.cd2strm-page .k.mod,.cd2strm-page .k.evt{background:rgba(22,119,255,.08);color:#0958d9;border:1px solid rgba(22,119,255,.35)}
.cd2strm-page .k.del{background:#fff1f0;color:#cf1322;border:1px solid #ffccc7}
.cd2strm-page .k.warn{background:#fffbe6;color:#d48806;border:1px solid #ffe58f}
.cd2strm-page .k.skip,.cd2strm-page .k.man,.cd2strm-page .k.grey{background:#fafafa;color:#8c8c8c;border:1px solid #e0e0e0}
.cd2strm-page .idx{font:700 11px ui-monospace,Consolas;color:#0550ae;background:#ddf4ff;border:1px solid #a8d8f5;border-radius:5px;padding:1px 7px;flex:none}
/* 开关：GitHub 式 36×22 圆角开关，16px 滑块 */
.cd2strm-page .cd2strm-sw{display:inline-block;position:relative;width:36px;height:22px;vertical-align:middle;flex:none}
.cd2strm-page .cd2strm-sw .v-selection-control{min-height:22px!important}
.cd2strm-page .cd2strm-sw .v-selection-control__wrapper{width:36px;height:22px}
.cd2strm-page .cd2strm-sw .v-selection-control__input{transform:scale(.9)}
.cd2strm-page .cd2strm-sw .v-selection-control__input:before{opacity:0}
.cd2strm-page .cd2strm-sw .v-switch__track{background:#818b96;opacity:1;height:22px;width:36px;border-radius:999px}
.cd2strm-page .cd2strm-sw .v-switch__thumb{background:#fff;height:16px;width:16px;top:3px;box-shadow:0 1px 2px rgba(0,0,0,.15)}
.cd2strm-page .cd2strm-sw .v-selection-control--dirty .v-switch__track{background:#1f883d}
.cd2strm-page .cd2strm-enable-head{display:inline-flex;align-items:center;flex:0 0 auto}
.cd2strm-page .cd2strm-enable-head .v-switch{margin:0}
.cd2strm-page .cd2strm-enable-head .v-selection-control{--v-selection-control-size:22px}
.cd2strm-page .cd2strm-enable-head .v-switch__track{background:#818b96;opacity:1}
.cd2strm-page .cd2strm-enable-head .v-selection-control--dirty .v-switch__track{background:#1f883d;opacity:1}
/* 读屏副本 + 焦点环 */
.cd2strm-page .cd2strm-sr{position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0}
.cd2strm-page [tabindex]:focus-visible,.cd2strm-page summary:focus-visible{outline:2px solid #0969da;outline-offset:2px;border-radius:4px}
.cd2strm-page .cd2strm-gwrap{margin-top:4px;min-width:0}
.cd2strm-page .cd2strm-gwrap>summary{cursor:pointer}
.cd2strm-page .cd2strm-gdet{margin:4px 0 2px 12px;display:grid;gap:2px;min-width:0}
.cd2strm-page .cd2strm-empty--act{text-align:left;padding:12px 14px}
@media(max-width:980px){.cd2strm-page .cd2strm-kpis{grid-template-columns:repeat(4,1fr)}}
@media(max-width:640px){.cd2strm-page .cd2strm-kpis{grid-template-columns:repeat(2,1fr)}}
"""


def _style_block() -> Dict[str, Any]:
    """注入本插件页面的受控样式（PageRender 会用 innerHTML 渲染该 style 节点）。"""
    return {"component": "style", "html": PAGE_CSS}


# 配置页受控样式：限定在 .cd2strm-form 内。
FORM_CSS = """
.cd2strm-form{font:14px/1.45 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif;color:#1f2328;
background:#edf0f4;background-image:radial-gradient(48vw 30vw at 90% -8%,#e2e8f1,transparent 60%),radial-gradient(42vw 28vw at -8% 0%,#e6ebf3,transparent 55%);
margin:-16px -16px 0;padding:16px 16px 20px;letter-spacing:normal;-webkit-font-smoothing:antialiased}
.cd2strm-form *,.cd2strm-form *::before,.cd2strm-form *::after{box-sizing:border-box}
.cd2strm-form .cd2strm-sr{position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0}
.cd2strm-form .cd2strm-box{background:#fff;border:1px solid #e8ebf0;border-radius:12px;margin-bottom:16px;overflow:hidden;
box-shadow:0 1px 2px rgba(31,35,40,.05),0 14px 34px -18px rgba(31,35,40,.35);
transition:transform .22s cubic-bezier(.2,.8,.2,1),box-shadow .22s}
.cd2strm-form .cd2strm-box:hover{transform:translateY(-2px);box-shadow:0 2px 5px rgba(31,35,40,.07),0 22px 46px -20px rgba(31,35,40,.45)}
/* 组卡默认折叠：details + summary 头，原生三角去掉、自绘 ▶/▼ */
.cd2strm-form details.cd2strm-ffold{padding:0}
.cd2strm-form details.cd2strm-ffold>summary{cursor:pointer;list-style:none}
.cd2strm-form details.cd2strm-ffold>summary::-webkit-details-marker{display:none}
.cd2strm-form details.cd2strm-ffold>summary::before{content:"\\25B8";font-size:10px;color:#818b96;flex:none}
.cd2strm-form details.cd2strm-ffold[open]>summary::before{content:"\\25BE"}
.cd2strm-form details.cd2strm-ffold:not([open])>summary{border-bottom:0}
.cd2strm-form .cd2strm-box-hd{display:flex;align-items:center;gap:10px;padding:11px 16px;background:#fafbfc;border-bottom:1px solid #e8ebf0;flex-wrap:wrap}
.cd2strm-form .cd2strm-box-hd b{font-size:14.5px;font-weight:650}
.cd2strm-form .cd2strm-box-hd .sp{flex:1}
.cd2strm-form .cd2strm-box-hd .r{font-size:12px;color:#59636e}
.cd2strm-form .cd2strm-box-bd{padding:6px 0}
/* 表单行：150px 标签 + 控件 */
.cd2strm-form .cd2strm-f{display:grid;grid-template-columns:150px 1fr;gap:0 12px;padding:6px 14px;border-bottom:1px solid #eef1f4;align-items:start}
.cd2strm-form .cd2strm-f:last-child{border-bottom:0}
.cd2strm-form .cd2strm-f>label{font-size:12.5px;font-weight:600;padding-top:5px}
.cd2strm-form .cd2strm-f>label small{display:block;font-weight:400;color:#818b96;font-size:11px;margin-top:2px}
.cd2strm-form .cd2strm-f .tip{font-size:11.5px;color:#818b96;margin-top:4px}
.cd2strm-form .cd2strm-fctl{display:flex;gap:8px;align-items:center;flex-wrap:wrap;min-width:0}
.cd2strm-form .cd2strm-frow{display:inline-flex;gap:6px;align-items:center;flex-wrap:wrap;min-height:28px}
.cd2strm-form .cd2strm-frow .lbl{font-size:12px;color:#334155}
.cd2strm-form .cd2strm-f>label{display:flex;align-items:center;gap:5px}
.cd2strm-form .cd2strm-f>label small{color:#818b96;font-weight:400}
/* 输入控件：GitHub 式描边，统一 28px 高 / 13px 字号 / 控件列上限 560px 宽 */
.cd2strm-form .v-input{--v-input-control-height:28px}
.cd2strm-form .v-field{--v-field-padding-top:0px;--v-field-padding-bottom:0px;--v-field-padding-start:8px;--v-field-padding-end:8px;border-radius:6px!important;background:#fff}
.cd2strm-form .v-field__field{border:1px solid #d1d9e0!important;border-radius:6px;min-height:28px}
.cd2strm-form .v-field--focused .v-field__field{border-color:#0969da!important;box-shadow:0 0 0 3px rgba(9,105,218,.2)}
.cd2strm-form .v-field__outline{display:none}
.cd2strm-form .v-field__prepend-inner,.cd2strm-form .v-field__append-inner{padding-top:4px}
.cd2strm-form .v-field__input,.cd2strm-form input,.cd2strm-form textarea{font-size:13px;min-height:28px;padding:2px 0}
.cd2strm-form .cd2strm-mono input,.cd2strm-form .cd2strm-mono .v-field__input,.cd2strm-form .cd2strm-mono textarea{font-family:ui-monospace,Consolas,monospace;font-size:12px}
.cd2strm-form .v-input--density-compact:not(.v-switch){--v-input-control-height:28px;--v-input-padding-top:0}
.cd2strm-form .v-field--no-label{--v-field-padding-top:0px;--v-field-padding-bottom:0px}
.cd2strm-form .v-field-label{position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0}
.cd2strm-form .v-messages{display:none}
.cd2strm-form .cd2strm-fctl>.v-input{max-width:560px}
.cd2strm-form .cd2strm-fctl>.v-input--select{max-width:260px}
/* 开关：VSwitch 压小 + 灰/绿轨道（近似稿药丸） */
.cd2strm-form .cd2strm-sw{display:inline-flex;align-items:center;flex:none;vertical-align:middle}
.cd2strm-form .cd2strm-sw .v-input,.cd2strm-form .cd2strm-sw .v-selection-control{margin:0}
.cd2strm-form .cd2strm-sw .v-selection-control{--v-selection-control-size:22px;min-height:22px}
.cd2strm-form .cd2strm-sw .v-switch__track{background:#818b96;opacity:1;height:14px;width:34px;border-radius:999px}
.cd2strm-form .cd2strm-sw .v-switch__thumb{background:#fff;height:16px;width:16px;box-shadow:0 1px 2px rgba(0,0,0,.25)}
.cd2strm-form .cd2strm-sw .v-selection-control--dirty .v-switch__track{background:#1f883d;opacity:1}
.cd2strm-form .cd2strm-sw .v-selection-control--dirty .v-switch__thumb{background:#fff}
.cd2strm-form .cd2strm-enable-head{display:inline-flex;align-items:center;flex:0 0 auto}
.cd2strm-form .cd2strm-enable-head .v-switch{margin:0}
/* 按钮 */
.cd2strm-form .cd2strm-btn{display:inline-flex;align-items:center;gap:6px;border:1px solid #d1d9e0;background:#f6f8fa;border-radius:6px;padding:3px 10px;font-size:12px;font-weight:600;color:#1f2328;cursor:pointer}
.cd2strm-form .cd2strm-btn:hover{background:#eef1f4;border-color:#afb8c1}
.cd2strm-form .cd2strm-btn.pri{background:#1f883d;border-color:#1f883d;color:#fff}
.cd2strm-form .cd2strm-btn.dan{color:#cf222e}
.cd2strm-form .cd2strm-btn.dan:hover{background:#ffebe9;border-color:#cf222e}
/* 标签 */
.cd2strm-form .cd2strm-lbl{display:inline-flex;align-items:center;gap:5px;border:1px solid #d1d9e0;background:#eff2f5;border-radius:999px;padding:0 8px;font-size:11.5px;font-weight:600;color:#59636e}
/* 配置页顶部下划线页签 */
.cd2strm-form .cd2strm-tabs{display:flex;gap:2px;margin-bottom:14px;border-bottom:1px solid #e8ebf0;flex-wrap:wrap}
.cd2strm-form .cd2strm-tab{padding:8px 12px;font-size:13px;color:#59636e;border-bottom:2px solid transparent;cursor:pointer}
.cd2strm-form .cd2strm-tab:hover{color:#1f2328}
.cd2strm-form .cd2strm-tab.on{color:#1f2328;font-weight:600;border-bottom-color:#fd8c73}
.cd2strm-form .cd2strm-idx{font:700 11px ui-monospace,Consolas;color:#0550ae;background:#ddf4ff;border:1px solid #a8d8f5;border-radius:5px;padding:1px 7px;flex:none}
.cd2strm-form [tabindex]:focus-visible{outline:2px solid #0969da;outline-offset:2px;border-radius:4px}
@media(max-width:760px){.cd2strm-form .cd2strm-f{grid-template-columns:110px 1fr}}
"""


def _form_style_block() -> Dict[str, Any]:
    """配置页样式注入（text 而非 html：避免嵌套 style 在部分 WebView 失效）。"""
    return {"component": "style", "text": FORM_CSS}


# 关键视觉的内联兜底（宿主不应用注入 CSS 时仍保有边框/底色/圆角）
def _box_style() -> Dict[str, Any]:
    return {"background": SURFACE, "border": f"1px solid {BOX_BORDER}", "border-radius": "12px",
            "margin": "0 auto 16px", "max-width": "1220px", "overflow": "hidden",
            "box-shadow": "0 1px 2px rgba(31,35,40,.05),0 14px 34px -18px rgba(31,35,40,.35)"}


def _hd_style() -> Dict[str, Any]:
    return {"display": "flex", "align-items": "center", "gap": "10px", "padding": "11px 16px",
            "background": HEAD_BG, "border-bottom": f"1px solid {BOX_BORDER}", "flex-wrap": "wrap"}


def _apply_inline_styles(node: Any) -> Any:
    """递归给表单关键容器补内联样式（面板头/面板体），保证降级也有边框底色。"""
    if isinstance(node, list):
        for item in node:
            _apply_inline_styles(item)
        return node
    if not isinstance(node, dict):
        return node
    props = node.get("props")
    if isinstance(props, dict):
        classes = str(props.get("class") or "").split()
        merged: Dict[str, Any] = {}
        if "cd2strm-box" in classes:
            merged.update(_box_style())
        if "cd2strm-box-hd" in classes:
            merged.update(_hd_style())
        if "cd2strm-f" in classes:
            merged.update({"display": "grid", "grid-template-columns": "150px 1fr",
                           "gap": "0 12px", "padding": "6px 14px",
                           "border-bottom": f"1px solid {LINE}", "align-items": "start"})
        if "cd2strm-frow" in classes:
            merged.update({"display": "flex", "gap": "8px", "align-items": "center", "flex-wrap": "wrap"})
        if node.get("component") in ("VTextField", "VSelect", "VTextarea"):
            merged.setdefault("font-size", "12.5px")
        existing = props.get("style")
        if isinstance(existing, dict):
            merged.update(existing)
        if merged:
            props["style"] = merged
    content = node.get("content")
    if isinstance(content, list):
        _apply_inline_styles(content)
    return node


# 类型徽标配色（CD2 变更类型 / 触发方式）
CHANGE_LABELS = {"create": "新增", "delete": "删除", "rename": "改名"}
CHANGE_TONES = {"create": "new", "delete": "del", "rename": "mod"}


def _k(text: str, tone: str = "grey") -> Dict[str, Any]:
    """构造类型小徽标（GitHub 式：浅底细边，无彩色描边堆叠）。"""
    return {"component": "span", "props": {"class": f"k {tone}"}, "text": text}


def _change_k(change_type: str) -> Dict[str, Any]:
    key = str(change_type or "")
    return _k(CHANGE_LABELS.get(key, key or "变更"), CHANGE_TONES.get(key, "grey"))


def _lbl(text: str, dot: str = "") -> Dict[str, Any]:
    """灰底标签，可选状态圆点（ok/bad/warn/off）。"""
    content: List[Dict[str, Any]] = []
    if dot:
        content.append({"component": "span", "props": {"class": f"dt {dot}".strip()}})
    content.append({"component": "span", "text": text})
    return {"component": "span", "props": {"class": "cd2strm-lbl"}, "content": content}


def _sp() -> Dict[str, Any]:
    return {"component": "span", "props": {"class": "sp", "style": {"flex": "1"}}}


# 字段说明文案（配置页 tip 行 / 叹号浮层复用）
FIELD_TIPS: Dict[str, str] = {
    "g-onlyonce": "保存配置后立刻对所有目录组做一次扫描，执行完自动复位为关闭",
    "g-global_schedule_enabled": "按间隔自动全量扫描所有开启「本组定时扫描」的目录组",
    "g-global_schedule_hours": "自动扫描的间隔小时数（1～168）",
    "g-notify": "是否推送通知到 MoviePilot 已配置的消息渠道",
    "g-notify_only_matched": "开启后详情页隐藏「未匹配」通知卡片与相关计数",
    "g-notify_merge": "详情页把「同一目录 + 同类型」且在时间窗内的连续通知折叠成一条可展开的聚合行",
    "g-notify_merge_seconds": "相邻两条通知间隔超过这个秒数就不再合并；整组跨度最多 300 秒",
    "r-media_dir": "CD2 通知里落在这个目录（含子目录）的变更才会被本组处理；填容器内路径",
    "r-local_dir": "strm / 软链接生成到这里，目录结构按源目录的相对路径镜像",
    "r-exclude_dirs": "每行一条绝对路径；命中的变更不生成链接、也不同步元数据",
    "r-strm_template": "变量 {host} 播放主机 · {path} URL 编码后的云盘路径 · {raw} 未编码 · {local} 挂载路径；模板非法自动回退默认",
    "r-cloud_host": "仅「strm 内容＝云端直链」时使用；填 CD2 的播放主机",
    "r-link_exts": "分号分隔的视频后缀白名单，只有这些后缀才会生成链接",
    "r-metadata_exts": "分号分隔，决定哪些文件被当作元数据一起同步",
    "r-link_min_size": "0＝不限制；小于该体积的视频只计入「跳过」",
    "o-src": "CD2 通知里落在这个目录（含子目录）的变更才会交给整理链",
    "o-dst": "必须与 MoviePilot「目录配置」里的 library_path 完全一致",
    "o-exclude_dirs": "每行一条绝对路径；命中的变更不交给整理链",
    "o-notify": "整理完成后推送结果通知",
    "d-path1": "监听目录：它里面发生删除时，触发一次镜像移动",
    "d-path2": "镜像目录：监听目录里删了什么，就把这里的对应对象移到回收站",
    "d-path3": "回收站：从镜像目录移过来的对象放这里，同名会加时间戳",
    "d-media_exts": "仅用于把监听目录里的 .strm 换算成镜像目录中的视频文件",
    "d-protect": "四种写法，每行一条：文件夹名 / 无后缀文件名 / .后缀 / 文件名+后缀；命中者不移动",
    "d-notify": "镜像移动完成后推送结果通知",
}


# ---------------------------------------------------------------- 配置页控件

def _tip(key: str) -> Dict[str, Any]:
    """字段说明浮层（叹号图标 + 悬停文本）。"""
    text = FIELD_TIPS.get(key, "")
    return {
        "component": "span",
        "props": {"tabindex": "0", "title": text, "style": {"display": "inline-flex", "align-items": "center"}},
        "content": [
            {"component": "span", "props": {"style": _tip_icon()}},
            {"component": "span", "props": {"class": "cd2strm-sr"}, "text": text},
        ],
    }


def _tip_icon() -> Dict[str, Any]:
    return {
        "flex": "0 0 auto", "display": "inline-block", "width": "13px", "height": "13px",
        "opacity": ".5", "background-repeat": "no-repeat", "background-position": "center",
        "background-size": "contain", "cursor": "help",
        "background-image": (
            "url(\"data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'>"
            "<path d='M11 9h2V7h-2m1 13c-4.41 0-8-3.59-8-8s3.59-8 8-8 8 3.59 8 8-3.59 8-8 8"
            "m-1 15h2v-6h-2z' fill='%2359636e'/></svg>\")"
        ),
    }


def _field_label(label: str, tip_key: str = "", sub: str = "") -> Dict[str, Any]:
    # 提示图标按用户要求全部移除（tip_key 仍接受但不再渲染 ⓘ）
    content: List[Dict[str, Any]] = [{"component": "span", "text": label}]
    if sub:
        content.append({"component": "small", "text": sub})
    return {"component": "label", "content": content}


def _f_row(label: str, control: Any, tip_key: str = "", sub: str = "") -> Dict[str, Any]:
    """一行配置：150px 标签 + 控件。control 可为节点或节点列表。"""
    ctl = control if isinstance(control, list) else [control]
    return {
        "component": "div",
        "props": {"class": "cd2strm-f"},
        "content": [
            _field_label(label, tip_key, sub),
            {"component": "div", "props": {"class": "cd2strm-fctl"}, "content": ctl},
        ],
    }


def _field(model: str, hint: str = "", password: bool = False, mono: bool = False,
           width: str = "100%", maxw: str = "", label: str = "") -> Dict[str, Any]:
    """Vuetify 文本框：显式宽度（避免在 flex 行里塌陷），model 双向绑定。"""
    props: Dict[str, Any] = {
        "model": model, "density": "compact", "variant": "outlined", "hide-details": True,
        "placeholder": hint, "maxlength": 512,
        "style": {"width": width, "max-width": maxw or width},
    }
    if label:
        # 可访问名走 Vuetify 原生 label（FORM_CSS 已把它裁成读屏可见的 1px）
        props["label"] = label
    if password:
        props["type"] = "password"
    control = {"component": "VTextField", "props": props}
    if mono:
        control["props"]["class"] = "cd2strm-mono"
    return control


def _text(model: str, label: str, hint: str = "", password: bool = False,
          mono: bool = False, tip: str = "", width: str = "min(100%,560px)",
          maxw: str = "") -> Dict[str, Any]:
    return _f_row(label, _field(model, hint, password, mono, width, maxw, label), tip)


def _number(model: str, label: str, min_value: int = 0, max_value: int = 9999,
            tip: str = "") -> Dict[str, Any]:
    control = {
        "component": "VTextField",
        "props": {
            "model": model, "label": label, "type": "number", "min": min_value, "max": max_value,
            "density": "compact", "variant": "outlined", "hide-details": True,
            "style": {"width": "96px", "max-width": "96px"},
        },
    }
    return _f_row(label, control, tip)


def _select(model: str, label: str, items: List[Dict[str, str]], tip: str = "",
            width: str = "150px") -> Dict[str, Any]:
    control = {
        "component": "VSelect",
        "props": {
            "model": model, "label": label, "items": items, "density": "compact", "variant": "outlined",
            "hide-details": True, "style": {"width": width, "max-width": width},
        },
    }
    return _f_row(label, control, tip)


def _textarea(model: str, label: str, hint: str = "", tip: str = "") -> Dict[str, Any]:
    control = {
        "component": "VTextarea",
        "props": {
            "model": model, "label": label, "rows": 2, "density": "compact", "variant": "outlined",
            "hide-details": True, "placeholder": hint, "maxlength": 4096,
            "style": {"width": "min(100%,560px)", "max-width": "560px"},
        },
    }
    return _f_row(label, control, tip)


def _switch_ctl(model: str, aria: str = "") -> List[Dict[str, Any]]:
    """GitHub 式开关。

    用 VSwitch（宿主已证实能渲染，双向绑模型），外层 span.cd2strm-sw 供 CSS 压小并改轨道色。
    （原生 span+表达式会让配置弹窗渲染期崩溃、整页打不开，故不用。）"""
    return [{
        "component": "span",
        "props": {"class": "cd2strm-sw"},
        "content": [{
            "component": "VSwitch",
            "props": {"model": model, "density": "compact", "hide-details": True,
                      "color": "#1f883d", "aria-label": aria or model},
        }],
    }]


def _switch_pair(model: str, text: str, tip_key: str = "") -> Dict[str, Any]:
    """行内「开关 + 文字」组合（用于一行放多个开关）。提示图标已移除。"""
    node: List[Dict[str, Any]] = list(_switch_ctl(model, text))
    node.append({"component": "span", "props": {"class": "lbl"}, "text": text})
    return {"component": "span", "props": {"class": "cd2strm-frow"}, "content": node}


def _switch_row(model: str, label: str, tip_key: str = "", sub: str = "") -> Dict[str, Any]:
    """整行一个开关：标签列 + 开关。"""
    return _f_row(label, _switch_ctl(model, label), tip_key, sub)


def _f_tip_line(key: str) -> Dict[str, Any]:
    """控件下方的说明行（tip 文本）。"""
    return {"component": "div", "props": {"class": "tip"},
            "content": [{"component": "span", "text": FIELD_TIPS.get(key, "")}]}


def _form_box(title: str, body: List[Dict[str, Any]], right: Any = None,
              idx: Optional[int] = None, head_switch: Optional[str] = None) -> Dict[str, Any]:
    """一张配置面板：面板头（可选序号 + 标题 + 右侧说明/开关）+ 面板体。"""
    head: List[Dict[str, Any]] = []
    if idx is not None:
        head.append({"component": "span", "props": {"class": "idx"}, "text": str(idx)})
    head.append({"component": "b", "text": title})
    head.append(_sp())
    if right is not None:
        head.append(right if isinstance(right, dict) else {"component": "span", "content": right})
    if head_switch:
        head.extend(_switch_ctl(head_switch, "启用本组"))
    return {
        "component": "div",
        "props": {"class": "cd2strm-box"},
        "content": [
            {"component": "div", "props": {"class": "cd2strm-box-hd"}, "content": head},
            {"component": "div", "props": {"class": "cd2strm-box-bd"}, "content": body},
        ],
    }


def _form_fold(title: str, body: List[Dict[str, Any]], right: Any = None,
               idx: Optional[int] = None, head_switch: Optional[str] = None) -> Dict[str, Any]:
    """一张默认折叠的配置面板（原生 details）：点面板头展开。开关在 summary 内，
    外层 span 拦截 click 冒泡，避免点开关连带展开/收起。序号并入标题文字，不再单列徽标。"""
    head: List[Dict[str, Any]] = []
    head.append({"component": "b", "text": f"{idx} {title}" if idx is not None else title})
    head.append(_sp())
    if right is not None:
        head.append(right if isinstance(right, dict) else {"component": "span", "content": right})
    if head_switch:
        head.append({"component": "span", "props": {"class": "cd2strm-enable-head",
                                                    "onClick": "(event) => { event.stopPropagation(); }"},
                     "content": _switch_ctl(head_switch, "启用本组")})
    return {
        "component": "details",
        "props": {"class": "cd2strm-box cd2strm-ffold"},
        "content": [
            {"component": "summary", "props": {"class": "cd2strm-box-hd"}, "content": head},
            {"component": "div", "props": {"class": "cd2strm-box-bd"}, "content": body},
        ],
    }


def _fold_box(title: str, summary_extra: List[Dict[str, Any]], body: List[Dict[str, Any]],
              opened: bool = False, idx: Optional[int] = None,
              head_switch: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """详情页可折叠面板：summary 头 + body。序号并入标题文字，不再单列徽标。"""
    head: List[Dict[str, Any]] = [{"component": "span", "props": {"class": "ar"}, "text": "▶"}]
    head.append({"component": "b", "text": f"{idx} {title}" if idx is not None else title})
    head.extend(summary_extra)
    head.append(_sp())
    if head_switch:
        head.append(head_switch)
    props: Dict[str, Any] = {"class": "cd2strm-fold"}
    if opened:
        props["open"] = True
    return {
        "component": "details",
        "props": props,
        "content": [
            {"component": "summary", "content": head},
            {"component": "div", "props": {"class": "cd2strm-fold-bd"}, "content": body},
        ],
    }


# ---------------------------------------------------------------- 配置页：按钮 / 复制 / 新建槽位

KEY_NAV = ("(event) => { if (event.key === 'Enter' || event.key === ' ') "
           "{ event.preventDefault(); event.currentTarget.click(); } }")


def _btn_span(text: str, script: str, cls: str = "cd2strm-btn") -> Dict[str, Any]:
    """配置页里的原生按钮（onClick 字符串改表单模型，不调接口）。"""
    return {
        "component": "span",
        "props": {
            "class": cls, "role": "button", "tabindex": "0", "onClick": script, "onKeydown": KEY_NAV,
        },
        "text": text,
    }


def _copy_button(prefix: str, fields: List[str], source_index: int, target_index: int,
                 slot_flag: str) -> Dict[str, Any]:
    """「复制这一组」：把本组全部字段写进下方新建槽位（纯前端赋值）。"""
    assignments = "; ".join(
        f"{prefix}{target_index}_{name} = {prefix}{source_index}_{name}" for name in fields
    )
    show_slot = (f"{slot_flag} = Math.max("
                 f"(typeof {slot_flag} === 'undefined' ? 0 : {slot_flag}), 1)")
    script = f"(event) => {{ {assignments}; {show_slot}; }}"
    return _btn_span("复制这一组", script, "cd2strm-btn")


def _exclude_button(text: str, title: str, script: str) -> Dict[str, Any]:
    return {
        "component": "span",
        "props": {
            "class": "cd2strm-btn", "title": title, "role": "button", "tabindex": "0",
            "onClick": script, "onKeydown": KEY_NAV,
            "style": {"padding": "1px 8px", "line-height": "20px"},
        },
        "text": text,
    }


def _exclude_row(index: int) -> Dict[str, Any]:
    """全局排除目录的一行：输入框 + 「＋」（第 2 行起另有「－」）。"""
    count_expr = "(typeof exclude_row_count === 'undefined' ? 1 : exclude_row_count)"
    control = {
        "component": "VTextField",
        "props": {
            "model": f"gx_{index}", "label": f"排除目录 {index}", "density": "compact", "variant": "outlined", "hide-details": True,
            "placeholder": "/mnt/CloudNAS/115/media/不想生成 strm 的目录",
            "class": "cd2strm-mono",
            "style": {"flex": "1 1 0%", "min-width": "0", "width": "auto", "max-width": "560px"},
        },
    }
    actions = [_exclude_button(
        "＋ 添加一行", "再加一行排除目录",
        "(event) => { var c = %s; exclude_row_count = (c >= %d ? %d : c + 1); }"
        % (count_expr, MAX_GLOBAL_EXCLUDES, MAX_GLOBAL_EXCLUDES))]
    if index >= 2:
        actions.append(_exclude_button(
            "－", "收起本行（清空该行内容）",
            "(event) => { gx_%d = ''; var c = %s; if (c <= %d) { exclude_row_count = (c <= 1 ? 1 : c - 1); } }"
            % (index, count_expr, index)))
    row = _f_row(f"排除目录 {index}", [control, *actions])
    if index >= 2:
        # style 必须排在 show 之前：宿主 show 分支写 display，被 style 覆盖会全显示（实机踩坑）
        row["props"]["style"] = {"display": "grid"}
        prev_expr = f"(typeof gx_{index - 1} !== 'undefined' && gx_{index - 1} !== '')"
        row["props"]["show"] = "{{ %s >= %d || %s }}" % (count_expr, index, prev_expr)
    return row


def _new_group_fold(*, title: str, index: int, prefix: str, fields: List[str], slot_flag: str,
                    body: Dict[str, Any]) -> Dict[str, Any]:
    """通用「新建槽位」：默认隐藏，点「＋」或某组「复制这一组」后出现。"""
    guard = f"(typeof {slot_flag} === 'undefined' ? 0 : {slot_flag})"
    clear = "; ".join(f"{prefix}{index}_{name} = ''" for name in fields) + f"; {slot_flag} = 0"
    add = f"(event) => {{ {slot_flag} = Math.max({guard}, 1); }}"
    # 关键：show 必须排在 style 之后（宿主 show 分支写 style.display，
    # 若 style 在 show 之后会被它覆盖、导致隐藏失效——见备份踩坑记录）。
    # 触发器：裸按钮（不再是卡片）
    trigger = {
        "component": "div",
        "props": {"class": "cd2strm-newbtn",
                  "style": {"padding": "4px 2px 14px", "textAlign": "center"},
                  "show": "{{ %s < 1 }}" % guard},
        "content": [_btn_span(f"＋ {title}", add)],
    }
    # 表单槽：仅在点「＋ / 复制这一组」后出现。先给 style 占位再放 show，
    # 让 _apply_inline_styles 原地更新 style 而不把它挪到 show 之后。
    slot_box = {
        "component": "div",
        "props": {"class": "cd2strm-box", "style": _box_style(), "show": "{{ %s >= 1 }}" % guard},
        "content": [
            {"component": "div", "props": {"class": "cd2strm-box-hd"},
             "content": [
                 {"component": "b", "text": title},
                 _k("保存后生效", "new"),
                 _sp(),
                 _btn_span("清空槽位", f"(event) => {{ {clear}; }}", "cd2strm-btn dan"),
             ]},
            {"component": "div", "props": {"class": "cd2strm-box-bd"}, "content": [body]},
        ],
    }
    return {"component": "div", "content": [trigger, slot_box]}


def _config_view_toggle() -> Dict[str, Any]:
    """配置页顶部下划线页签（sync/organize/mirror）：原生 span + onClick 改 config_view 模型。"""

    def tab(title: str, value: str) -> Dict[str, Any]:
        return {
            "component": "span",
            "props": {
                "class": "{{config_view == '%s' ? 'cd2strm-tab on' : 'cd2strm-tab'}}" % value,
                "role": "button", "tabindex": "0",
                "onClick": "(event) => { config_view = '%s'; }" % value,
                "onKeydown": ("(event) => { if (event.key === 'Enter' || event.key === ' ') "
                              "{ event.preventDefault(); config_view = '%s'; } }" % value),
            },
            "text": title,
        }

    return {"component": "div", "props": {"class": "cd2strm-tabs"},
            "content": [tab("配置 · 同步", "sync"), tab("配置 · 整理", "organize"),
                        tab("配置 · 镜像", "mirror")]}


def _view_wrap(view: str, content: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {"component": "div", "props": {"show": "{{config_view == '%s'}}" % view}, "content": content}


# ---------------------------------------------------------------- 配置页：全局卡片

def _global_config_box(config: Dict[str, Any]) -> Dict[str, Any]:
    """全局配置面板：启用与扫描 / 通知与合并 / 两个 CloudDrive 地址 / 全局排除目录。"""
    del config
    body: List[Dict[str, Any]] = [
        _f_row("启用与扫描", [
            _switch_pair("enabled", "启用插件"),
            _switch_pair("onlyonce", "保存后立即扫描一次", "g-onlyonce"),
            _switch_pair("global_schedule_enabled", "全局定时扫描", "g-global_schedule_enabled"),
            {"component": "span", "props": {"class": "lbl"}, "text": "间隔"},
            {"component": "VTextField", "props": {"model": "global_schedule_hours", "type": "number",
             "min": 1, "max": 168, "density": "compact", "variant": "outlined", "hide-details": True,
             "style": {"width": "72px", "max-width": "72px"}}},
            {"component": "span", "props": {"class": "lbl"}, "text": "小时"},
        ]),
        _f_row("通知与合并", [
            _switch_pair("notify", "发送通知", "g-notify"),
            _switch_pair("notify_only_matched", "详情页只显示命中", "g-notify_only_matched"),
            _switch_pair("notify_merge", "合并相邻通知", "g-notify_merge"),
            {"component": "span", "props": {"class": "lbl"}, "text": "时间窗"},
            {"component": "VSelect", "props": {"model": "notify_merge_seconds", "items": MERGE_WINDOW_ITEMS,
             "density": "compact", "variant": "outlined", "hide-details": True,
             "style": {"width": "120px", "max-width": "120px"}}},
        ]),
        _f_row("CloudDrive1", [
            *_switch_ctl("cd2_enabled", "CloudDrive1 启用"),
            {"component": "VTextField", "props": {"model": "cd2_host", "density": "compact",
             "variant": "outlined", "hide-details": True, "placeholder": "http://172.28.1.5:19798",
             "class": "cd2strm-mono", "style": {"width": "300px", "max-width": "300px"}}},
            {"component": "span", "props": {"class": "lbl"}, "text": "令牌"},
            {"component": "VTextField", "props": {"model": "cd2_token", "type": "password",
             "density": "compact", "variant": "outlined", "hide-details": True, "placeholder": "粘贴 API 令牌",
             "style": {"width": "220px", "max-width": "220px"}}},
        ]),
        _f_row("CloudDrive2", [
            *_switch_ctl("cd2_enabled2", "CloudDrive2 启用"),
            {"component": "VTextField", "props": {"model": "cd2_host2", "density": "compact",
             "variant": "outlined", "hide-details": True, "placeholder": "http://192.168.3.141:29798",
             "class": "cd2strm-mono", "style": {"width": "300px", "max-width": "300px"}}},
            {"component": "span", "props": {"class": "lbl"}, "text": "令牌"},
            {"component": "VTextField", "props": {"model": "cd2_token2", "type": "password",
             "density": "compact", "variant": "outlined", "hide-details": True, "placeholder": "粘贴 API 令牌",
             "style": {"width": "220px", "max-width": "220px"}}},
        ]),
        _f_row("全局排除目录", [
            {"component": "span", "props": {"class": "sub"},
             "text": "对所有目录组生效；命中即跳过，计入「排除」计数"},
        ]),
    ]
    body.extend(_exclude_row(index) for index in range(1, MAX_GLOBAL_EXCLUDES + 1))
    return _form_box("全局配置", body,
                     right={"component": "span", "props": {"class": "r"},
                            "text": "保存后写入 config/CD2StrmSync.json"})


def _rule_card(index: int) -> Dict[str, Any]:
    """单个目录组的字段（面板体）。固定项按设计稿收成一行说明。"""
    body: List[Dict[str, Any]] = [
        _text(rule_key(index, "name"), "组名称", "例如：115 电视剧", width="420px"),
        _text(rule_key(index, "media_dir"), "源目录（云盘）", "/mnt/CloudNAS/115/media/电视剧",
              mono=True, tip="r-media_dir"),
        _text(rule_key(index, "local_dir"), "目的目录（本地）", "/mnt/CloudNAS/strm/media/电视剧",
              mono=True, tip="r-local_dir"),
        _textarea(rule_key(index, "exclude_dirs"), "排除子目录", "每行一条绝对路径，留空", "r-exclude_dirs"),
        _text(rule_key(index, "strm_template"), "strm 模板", DEFAULT_STRM_TEMPLATE,
              mono=True, tip="r-strm_template"),
        _text(rule_key(index, "cloud_host"), "strm 播放主机", "192.168.3.202:19798", tip="r-cloud_host"),
        _text(rule_key(index, "link_exts"), "视频后缀", DEFAULT_LINK_EXTS, tip="r-link_exts"),
        _text(rule_key(index, "metadata_exts"), "元数据后缀", DEFAULT_METADATA_EXTS, tip="r-metadata_exts"),
        _f_row("链接与元数据", [
            _switch_pair(rule_key(index, "update_link"), "更新链接"),
            _switch_pair(rule_key(index, "update_metadata"), "更新元数据"),
            _switch_pair(rule_key(index, "metadata_overwrite"), "覆盖元数据"),
            _switch_pair(rule_key(index, "metadata_skip"), "跳过已存在"),
        ]),
        _f_row("删除联动 / 清理无效", [
            _switch_pair(rule_key(index, "on_delete_remove_link"), "移除链接"),
            _switch_pair(rule_key(index, "on_delete_remove_metadata"), "移除元数据"),
            _switch_pair(rule_key(index, "clean_invalid_dir"), "目录"),
            _switch_pair(rule_key(index, "clean_invalid_link"), "链接"),
            _switch_pair(rule_key(index, "clean_invalid_metadata"), "元数据"),
        ]),
        _f_row("最小链接大小", [
            {"component": "VTextField", "props": {"model": rule_key(index, "link_min_size"),
             "type": "number", "min": 0, "max": 102400, "density": "compact", "variant": "outlined",
             "hide-details": True, "style": {"max-width": "80px"}}},
            {"component": "span", "props": {"class": "lbl"}, "text": "MB（0＝不限制）"},
            _switch_pair(rule_key(index, "schedule_enabled"), "本组定时扫描"),
        ]),
        _f_row("固定项", [
            {"component": "span", "props": {"class": "sub"},
             "text": "链接方式 strm · 内容云端直链 · 映射方式 cd2 · 扫描方式 精确 · 元数据模式 local —— 插件已固定，不提供配置"},
        ]),
    ]
    return {"component": "div", "content": body}


def _rule_box(index: int, rule: SyncRule, copy_target: Optional[int] = None) -> Dict[str, Any]:
    """目录组配置面板：面板头（序号 + 组名 + 启用开关）+ 字段 + 复制入口。"""
    right: Any = {"component": "span", "props": {"class": "r"},
                  "text": f"{rule.media_dir or '未配置源'} → {rule.local_dir or '未配置目的'}"}
    box = _form_fold(rule.display_name(index), [_rule_card(index)], right=right,
                     idx=index + 1, head_switch=rule_key(index, "enabled"))
    if copy_target is not None:
        copy_row = {"component": "div", "props": {"class": "cd2strm-f"}, "content": [
            _field_label("组操作"),
            {"component": "div", "props": {"class": "cd2strm-frow"},
             "content": [_copy_button("r", rule_field_names(), index, copy_target, "new_rule_slots")]},
        ]}
        box["content"][1]["content"].append(copy_row)
    return box


def _organize_box(index: int, rule: OrganizeRule, copy_target: Optional[int] = None) -> Dict[str, Any]:
    body: List[Dict[str, Any]] = [
        _text(organize_key(index, "name"), "组名称", "例如：115 电影整理", width="420px"),
        _text(organize_key(index, "src"), "源目录", "/mnt/CloudNAS/115/media/AAA", mono=True, tip="o-src"),
        _text(organize_key(index, "dst"), "目标目录", "/mnt/CloudNAS/115/media", mono=True, tip="o-dst"),
        _textarea(organize_key(index, "exclude_dirs"), "排除子目录", "每行一条绝对路径，留空", "o-exclude_dirs"),
        _switch_row(organize_key(index, "notify"), "完成后通知", "o-notify"),
    ]
    right: Any = {"component": "span", "props": {"class": "r"},
                  "text": f"{rule.src.strip() or '未配置源'} → {rule.dst.strip() or '未配置目标'}"}
    box = _form_fold(rule.display_name(index), body, right=right,
                     idx=index + 1, head_switch=organize_key(index, "enabled"))
    if copy_target is not None:
        box["content"][1]["content"].append({"component": "div", "props": {"class": "cd2strm-f"}, "content": [
            _field_label("组操作"),
            {"component": "div", "props": {"class": "cd2strm-frow"},
             "content": [_copy_button("o", organize_field_names(), index, copy_target, "new_organize_slots")]},
        ]})
    return box


def _mirror_box(index: int, rule: MirrorRule, copy_target: Optional[int] = None) -> Dict[str, Any]:
    body: List[Dict[str, Any]] = [
        _text(mirror_key(index, "name"), "组名称", "例如：115 国产剧镜像", width="420px"),
        _text(mirror_key(index, "path1"), "监听目录", "/mnt/CloudNAS/strm/media", mono=True, tip="d-path1"),
        _text(mirror_key(index, "path2"), "镜像目录", "/mnt/CloudNAS/115/media", mono=True, tip="d-path2"),
        _text(mirror_key(index, "path3"), "回收站", "/mnt/CloudNAS/115/media/media_回收站", mono=True, tip="d-path3"),
        _text(mirror_key(index, "media_exts"), "媒体后缀", DEFAULT_LINK_EXTS, tip="d-media_exts"),
        _textarea(mirror_key(index, "protect"), "保护白名单", "每行一条：文件夹名 / 无后缀文件名 / .后缀 / 文件名+后缀", "d-protect"),
        _switch_row(mirror_key(index, "notify"), "完成后通知", "d-notify"),
    ]
    right: Any = {"component": "span", "props": {"class": "r"},
                  "text": f"监听 {rule.path1.strip() or '未配置'} · 保护 {len(rule.protect_list)} 项"}
    box = _form_fold(rule.display_name(index), body, right=right,
                     idx=index + 1, head_switch=mirror_key(index, "enabled"))
    if copy_target is not None:
        box["content"][1]["content"].append({"component": "div", "props": {"class": "cd2strm-f"}, "content": [
            _field_label("组操作"),
            {"component": "div", "props": {"class": "cd2strm-frow"},
             "content": [_copy_button("d", mirror_field_names(), index, copy_target, "new_mirror_slots")]},
        ]})
    return box


def build_form(
    config: Dict[str, Any],
    rules: List[SyncRule],
    organize_rules: Optional[List[OrganizeRule]] = None,
    mirror_rules: Optional[List[MirrorRule]] = None,
) -> Dict[str, Any]:
    """构建插件配置表单（方案A GitHub 式）。"""
    organize_rules = organize_rules or []
    mirror_rules = mirror_rules or []
    sync_content: List[Dict[str, Any]] = [_global_config_box(config)]
    for index, rule in enumerate(rules):
        copy_target = len(rules) if len(rules) < MAX_RULES else None
        sync_content.append(_rule_box(index, rule, copy_target))
    if len(rules) < MAX_RULES:
        sync_content.append(_new_group_fold(title="新建目录组", index=len(rules), prefix="r",
                                            fields=rule_field_names(), slot_flag="new_rule_slots",
                                            body=_rule_card(len(rules))))
    organize_content: List[Dict[str, Any]] = [
        _form_box("总开关", [
            _switch_row("organize_enabled", "启用媒体整理"),
            _switch_row("organize_notify", "完成后通知"),
        ], right={"component": "span", "props": {"class": "r"}, "text": "与 STRM 同步完全隔离"}),
    ]
    for index, rule in enumerate(organize_rules):
        copy_target = len(organize_rules) if len(organize_rules) < MAX_ORGANIZE_RULES else None
        organize_content.append(_organize_box(index, rule, copy_target))
    if len(organize_rules) < MAX_ORGANIZE_RULES:
        organize_content.append(_new_group_fold(title="新建整理组", index=len(organize_rules), prefix="o",
                                                fields=organize_field_names(), slot_flag="new_organize_slots",
                                                body=_organize_body(len(organize_rules))))
    mirror_content: List[Dict[str, Any]] = [
        _form_box("总开关", [
            _switch_row("mirror_enabled", "启用镜像移动"),
            _switch_row("mirror_dry_run", "预演模式", sub="开启时只记录「将要移动什么」，不真正移动文件"),
            _switch_row("mirror_notify", "完成后通知"),
        ]),
    ]
    for index, rule in enumerate(mirror_rules):
        copy_target = len(mirror_rules) if len(mirror_rules) < MAX_MIRROR_RULES else None
        mirror_content.append(_mirror_box(index, rule, copy_target))
    if len(mirror_rules) < MAX_MIRROR_RULES:
        mirror_content.append(_new_group_fold(title="新建镜像组", index=len(mirror_rules), prefix="d",
                                              fields=mirror_field_names(), slot_flag="new_mirror_slots",
                                              body=_mirror_body(len(mirror_rules))))
    content: List[Dict[str, Any]] = [
        _form_style_block(),
        _config_view_toggle(),
        _view_wrap("sync", sync_content),
        _view_wrap("organize", organize_content),
        _view_wrap("mirror", mirror_content),
    ]
    form = {"component": "VForm", "props": {"class": "cd2strm-form"}, "content": content}
    return _apply_inline_styles(form)


def _organize_body(index: int) -> Dict[str, Any]:
    """整理组新建槽位字段（与 _organize_box 的 body 同构）。"""
    return {"component": "div", "content": [
        _text(organize_key(index, "name"), "组名称", "例如：115 电影整理", width="420px"),
        _text(organize_key(index, "src"), "源目录", "/mnt/CloudNAS/115/media/AAA", mono=True, tip="o-src"),
        _text(organize_key(index, "dst"), "目标目录", "/mnt/CloudNAS/115/media", mono=True, tip="o-dst"),
        _textarea(organize_key(index, "exclude_dirs"), "排除子目录", "每行一条绝对路径，留空", "o-exclude_dirs"),
        _switch_row(organize_key(index, "notify"), "完成后通知", "o-notify"),
    ]}


def _mirror_body(index: int) -> Dict[str, Any]:
    """镜像组新建槽位字段（与 _mirror_box 的 body 同构）。"""
    return {"component": "div", "content": [
        _text(mirror_key(index, "name"), "组名称", "例如：115 国产剧镜像", width="420px"),
        _text(mirror_key(index, "path1"), "监听目录", "/mnt/CloudNAS/strm/media", mono=True, tip="d-path1"),
        _text(mirror_key(index, "path2"), "镜像目录", "/mnt/CloudNAS/115/media", mono=True, tip="d-path2"),
        _text(mirror_key(index, "path3"), "回收站", "/mnt/CloudNAS/115/media/media_回收站", mono=True, tip="d-path3"),
        _text(mirror_key(index, "media_exts"), "媒体后缀", DEFAULT_LINK_EXTS, tip="d-media_exts"),
        _textarea(mirror_key(index, "protect"), "保护白名单", "每行一条：文件夹名 / 无后缀文件名 / .后缀 / 文件名+后缀", "d-protect"),
        _switch_row(mirror_key(index, "notify"), "完成后通知", "d-notify"),
    ]}


# ================================================================ 详情页底层工具

def _split_path(path: str) -> Tuple[str, str]:
    head, _, tail = str(path or "").rpartition("/")
    return head, tail


def _time_seconds(text: str) -> Optional[int]:
    """MM-DD HH:MM:SS → 绝对秒（按日期序数，跨午夜/跨月可比）。"""
    try:
        date_part, clock = str(text).split(" ")
        month, day = (int(item) for item in date_part.split("-"))
        hour, minute, second = (int(item) for item in clock.split(":"))
        today = _date.today()
        try:
            _date(today.year, month, day)
        except ValueError:
            # 平年没有 2-29（以及任何非法日号）：退到该月 28 日参与排序，
            # 而不是把整条时间戳判成不可解析——那会让合并与配对静默失效
            day = min(day, 28)
        ordinal = _date(today.year, month, day).toordinal()
        # 日志只有 MM-DD：跨年瞬间本年 1-1 会排在去年 12-31 之前，
        # 明显「未来」的时间戳按去年重算，保证合并与配对不被跨年数据打乱
        if (ordinal - today.toordinal()) * 86400 > _FUTURE_SKEW_SECONDS:
            ordinal = _date(today.year - 1, month, day).toordinal()
    except (ValueError, AttributeError):
        return None
    return ordinal * 86400 + (hour * 60 + minute) * 60 + second


def _merge_kind(event: Dict[str, Any]) -> str:
    if event.get("own_move"):
        return "move"
    return str(event.get("change_type") or "")


def _merge_events(events: List[Dict[str, Any]], seconds: int) -> List[List[Dict[str, Any]]]:
    """相邻「同目录 + 同类型」通知合并成组（events 最新在前）。"""
    if seconds <= 0:
        return [[event] for event in events]
    groups: List[Dict[str, Any]] = []
    for event in events:
        stamp = _time_seconds(str(event.get("time") or ""))
        key = (_merge_kind(event), _split_path(str(event.get("path") or ""))[0])
        if groups:
            current = groups[-1]
            if (current["key"] == key and stamp is not None and current["last"] is not None
                    and abs(current["last"] - stamp) <= seconds
                    and abs(current["first"] - stamp) <= MERGE_SPAN_LIMIT):
                current["rows"].append(event)
                current["last"] = stamp
                continue
        groups.append({"key": key, "rows": [event], "first": stamp, "last": stamp})
    return [item["rows"] for item in groups]


def _merge_actions(actions: List[Dict[str, Any]], seconds: int) -> List[List[Dict[str, Any]]]:
    if seconds <= 0:
        return [[action] for action in actions]
    groups: List[Dict[str, Any]] = []
    for action in actions:
        stamp = _time_seconds(str(action.get("time") or ""))
        key = (str(action.get("trigger") or ""), _split_path(str(action.get("path") or ""))[0])
        if groups:
            current = groups[-1]
            if (current["key"] == key and stamp is not None and current["last"] is not None
                    and abs(current["last"] - stamp) <= seconds
                    and abs(current["first"] - stamp) <= MERGE_SPAN_LIMIT):
                current["rows"].append(action)
                current["last"] = stamp
                continue
        groups.append({"key": key, "rows": [action], "first": stamp, "last": stamp})
    return [item["rows"] for item in groups]


def _group_span(rows: List[Dict[str, Any]]) -> Tuple[Optional[int], Optional[int]]:
    stamps = [s for s in (_time_seconds(str(r.get("time") or "")) for r in rows) if s is not None]
    if not stamps:
        return (None, None)
    return (min(stamps), max(stamps))


def _clamp_page(page: int, page_size: int, total: int) -> int:
    if page_size <= 0:
        return 1
    max_page = max(1, (total + page_size - 1) // page_size)
    return max(1, min(page, max_page))


def _page_window(items: List[Any], page: int, page_size: int) -> List[Any]:
    start = max(0, (page - 1) * page_size)
    return items[start:start + page_size]


def _int(value: Any, default: int = 0) -> int:
    """把任意值转成整数；脏数据（None、文本、列表）回落默认值，不让详情页整体崩。"""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _safe_count(stats: Dict[str, Any], key: str) -> int:
    return _int(stats.get(key), 0)


def _counters_text(actions: List[Dict[str, Any]]) -> str:
    """一组记录的计数合计：新增 N · 更新 N · 跳过 N · 失败 N · 元数据 N · 清理 N。"""
    total: Dict[str, int] = {}
    for action in actions:
        for key, value in (action.get("counters") or {}).items():
            total[key] = total.get(key, 0) + _int(value, 0)
    parts = [f"新增 {total.get('links_created', 0)}"]
    if total.get("links_updated"):
        parts.append(f"更新 {total['links_updated']}")
    parts.append(f"跳过 {total.get('links_skipped', 0)}")
    parts.append(f"失败 {total.get('links_failed', 0) + total.get('metadata_failed', 0)}")
    if total.get("metadata_copied"):
        parts.append(f"元数据 {total['metadata_copied']}")
    cleaned = (total.get("removed_links", 0) + total.get("removed_metadata", 0)
               + total.get("removed_dirs", 0))
    if cleaned:
        parts.append(f"清理 {cleaned}")
    return " · ".join(parts)


# ---------------------------------------------------------------- 表格与分页
# 宿主 PageRender 不保证支持原生 table 标签（现网全用 div 网格伪表格），因此表格一律用
# display:grid 的行渲染；列模板由 cols 参数按表内联，保证降级时仍有列宽。

def _trow(cells: List[Dict[str, Any]], cols: str, head: bool = False) -> Dict[str, Any]:
    style = {"display": "grid", "grid-template-columns": cols, "gap": "8px",
             "align-items": "start", "padding": "6px 14px",
             "border-bottom": f"1px solid {LINE}"}
    if head:
        style.update({"background": SOFT_BG, "border-bottom": f"1px solid {BORDER}",
                      "fontSize": "11.5px", "fontWeight": "600", "color": MUT})
    return {"component": "div", "props": {"class": "cd2strm-tr" + (" th" if head else ""),
                                          "style": style},
            "content": cells}


def _cell(node: Any, cls: str = "") -> Dict[str, Any]:
    props: Dict[str, Any] = {}
    if cls:
        props["class"] = cls
    return {"component": "div", "props": props,
            "content": node if isinstance(node, list) else [node]}


def _th(text: str) -> Dict[str, Any]:
    return {"component": "div", "text": text}


def _table(headers: List[str], rows: List[Dict[str, Any]], cols: str) -> Dict[str, Any]:
    body = [_trow([_th(h) for h in headers], cols, head=True), *rows]
    return {"component": "div", "props": {"class": "cd2strm-table"}, "content": body}


def _path_td(path: str, sub: str = "") -> List[Dict[str, Any]]:
    node = [{"component": "div", "props": {"class": "path", "title": path}, "text": path}]
    if sub:
        node.append({"component": "div", "props": {"class": "sub"}, "text": sub})
    return node


def _pager(plugin_id: str, api_token: str, key: str, page: int, page_size: int, total: int) -> Dict[str, Any]:
    """消息范围控制条（GitHub 式 pgr）：每页组数 + 上一页/下一页。翻页单位＝合并后的组。"""
    api = f"plugin/{plugin_id}/display?apikey={api_token}"
    sizes: List[Dict[str, Any]] = []
    for size in (5, 10, 20, 30, 50, 100):
        sizes.append({
            "component": "VBtn",
            "props": {"class": f"cd2strm-pg{' on' if size == page_size else ''}", "variant": "plain",
                      "aria-pressed": "true" if size == page_size else "false"},
            "text": str(size),
            "events": {"click": {"api": api, "method": "post", "params": {"index": key, "page_size": size}}},
        })
    max_page = max(1, (total + page_size - 1) // page_size) if page_size else 1

    def nav(text: str, target: int) -> Dict[str, Any]:
        return {"component": "VBtn", "props": {"class": "cd2strm-pg", "variant": "plain"}, "text": text,
                "events": {"click": {"api": api, "method": "post",
                           "params": {"index": key, "page": max(1, target)}}}}

    return {"component": "div", "props": {"class": "cd2strm-pgr"}, "content": [
        {"component": "span", "text": "每页"}, *sizes,
        nav("‹", page - 1),
        {"component": "span", "props": {"class": "txt-mut"}, "text": f"第 {page}/{max_page} 页 · 共 {total} 组"},
        nav("›", page + 1),
    ]}


def _enable_row(plugin_id: str, api_token: str, scope: str, index: int, enabled: bool) -> Dict[str, Any]:
    """详情页组头右侧的启用开关（点击写配置并整页重载）。"""
    return {
        "component": "div",
        "props": {"class": "cd2strm-enable-head",
                  "onClick": "(event) => { event.stopPropagation(); }"},
        "content": [{
            "component": "VSwitch",
            "props": {"model-value": bool(enabled), "color": "success", "hide-details": True,
                      "density": "compact", "aria-label": "启用本组"},
            "events": {"change": {"api": f"plugin/{plugin_id}/toggle?apikey={api_token}",
                                  "method": "post",
                                  "params": {"scope": scope, "index": index, "enabled": not enabled}}},
        }],
    }


def _btn(api: str, payload: Dict[str, Any], text: str, cls: str = "cd2strm-btn") -> Dict[str, Any]:
    """详情页调用插件接口的按钮（VBtn，按方案A 描边样式）。"""
    return {"component": "VBtn", "props": {"class": cls, "variant": "plain"}, "text": text,
            "events": {"click": {"api": api, "method": "post", "params": payload}}}


def _armed_btn(api: str, payload: Dict[str, Any], text: str, armed: bool, armed_text: str,
               dan: bool = True) -> Dict[str, Any]:
    base = "cd2strm-btn dan" if dan else "cd2strm-btn"
    if armed:
        return _btn(api, payload, armed_text, base + " armed")
    return _btn(api, payload, text, base)


def _progress_poller(plugin_id: str, api_token: str) -> Dict[str, Any]:
    """扫描进行中时轮询 /refresh，只更新进度文字；扫描结束整页刷新一次。

    三条硬约束（都在实机上踩过）：/refresh 只接受 POST，GET 会 405；
    响应不是 success 时一律按失败处理，不能当成「扫描已结束」去 reload（会成死循环）；
    进度容器是带 data-pkey 的 .cd2strm-progress，进度文字在它内部。
    """
    script = (
        "(vnode) => {"
        " if (window.__cd2strmPoll) { return; }"
        " var fails = 0, pending = false, busy = false;"
        " var setAll = (txt) => {"
        " document.querySelectorAll('[data-pkey] .cd2strm-prog-t')"
        ".forEach(el => { el.textContent = txt; }); };"
        " window.__cd2strmPoll = window.setInterval(() => {"
        " if (!document.querySelector('.cd2strm-page')) {"
        " window.clearInterval(window.__cd2strmPoll); window.__cd2strmPoll = null; return; }"
        " if (pending) { return; }"
        " pending = true;"
        " var ctl = new AbortController();"
        " var killer = window.setTimeout(() => ctl.abort(), 8000);"
        f" fetch('/api/v1/plugin/{plugin_id}/refresh?apikey={api_token}',"
        " { method: 'POST', headers: { 'Content-Type': 'application/json' },"
        " body: '{}', signal: ctl.signal })"
        ".then(r => r.ok ? r.json() : Promise.reject(new Error('http')))"
        ".then(j => {"
        " if (!j || j.success !== true) { return Promise.reject(new Error('payload')); }"
        " fails = 0;"
        " var d = j.data || {}, prog = d.progress || {};"
        " if (d.scanning) { busy = true; }"
        " document.querySelectorAll('[data-pkey]').forEach(el => {"
        " var t = el.querySelector('.cd2strm-prog-t');"
        " if (!t) { return; }"
        " var p = prog[el.getAttribute('data-pkey')];"
        " t.textContent = p"
        " ? ('扫描中 · 已处理 ' + (p.scanned || 0) + ' 个 · 用时 ' + (p.elapsed || 0)"
        " + 's · 阶段 ' + (p.stage || '准备'))"
        " : (d.scanning ? '扫描中 · 等待服务端回报进度' : '扫描已结束，正在刷新…'); });"
        " if (d.scanning) { return; }"
        " window.clearInterval(window.__cd2strmPoll); window.__cd2strmPoll = null;"
        " if (busy) { window.location.reload(); }"
        " }).catch(() => {"
        " fails += 1;"
        " var dead = fails >= 12;"
        " if (dead) {"
        " window.clearInterval(window.__cd2strmPoll); window.__cd2strmPoll = null;"
        " document.querySelectorAll('.cd2strm-prog i').forEach(el => {"
        " el.style.animation = 'none'; el.style.opacity = '.35'; }); }"
        " setAll(dead ? '进度获取失败（已停止重试），刷新页面重试'"
        " : '进度获取失败，正在重试…');"
        " }).finally(() => { window.clearTimeout(killer); pending = false; });"
        " }, 5000); }"
    )
    return {"component": "span", "props": {"class": "cd2strm-autorefresh", "onVnodeMounted": script}}


def _top_bar(plugin_id: str, api_token: str, view: str) -> Dict[str, Any]:
    """顶部：下划线页签（STRM 同步 / 媒体整理 / 镜像移动）。品牌文本按用户要求已去掉。"""
    api = f"plugin/{plugin_id}/view?apikey={api_token}"

    def tab(title: str, target: str) -> Dict[str, Any]:
        return {"component": "VBtn",
                "props": {"class": "cd2strm-tab" + (" on" if target == view else ""),
                          "variant": "plain", "aria-pressed": "true" if target == view else "false"},
                "text": title,
                "events": {"click": {"api": api, "method": "post", "params": {"view": target}}}}

    return {"component": "div", "props": {"class": "cd2strm-top"}, "content": [
        {"component": "div", "props": {"class": "cd2strm-tabs"},
         "content": [tab("STRM 同步", "sync"), tab("媒体整理", "organize"), tab("镜像移动", "mirror")]},
    ]}


def _subbar(title: str, badges: List[Dict[str, Any]], meta: str,
            buttons: List[Dict[str, Any]]) -> Dict[str, Any]:
    content: List[Dict[str, Any]] = [{"component": "h1", "text": title}]
    content.extend(badges)
    if meta:
        content.append({"component": "span", "props": {"class": "cd2strm-meta"}, "text": meta})
    content.append(_sp())
    content.extend(buttons)
    return {"component": "div", "props": {"class": "cd2strm-subbar"}, "content": content}


def _page_menu(plugin_id: str, api_token: str, view: str, status: Dict[str, Any],
               armed_keys: List[str], meta: str, badges: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """顶栏 + 子标题栏（含刷新 / 清除计数 / 清空通知与记录 / 清空日志）。"""
    buttons = [
        _btn(f"plugin/{plugin_id}/refresh?apikey={api_token}", {}, "刷新", "cd2strm-btn"),
        _armed_btn(f"plugin/{plugin_id}/clear-count?apikey={api_token}", {"scope": view},
                   "清除计数", f"clear-count:{view}" in armed_keys, "再次点击确认清除", dan=False),
        _armed_btn(f"plugin/{plugin_id}/clear-notify?apikey={api_token}",
                   {"scope": "all", "target": "all"}, "清空通知与记录",
                   "clear-notify:all:all" in armed_keys, "再次点击确认清空"),
        _armed_btn(f"plugin/{plugin_id}/clear-log?apikey={api_token}", {}, "清空日志",
                   "clear-log" in armed_keys, "再次点击确认清空"),
    ]
    return [_top_bar(plugin_id, api_token, view), _subbar(
        {"sync": "STRM 同步", "organize": "媒体整理", "mirror": "镜像移动"}[view],
        badges, meta, buttons)]


def _connection_box(status: Dict[str, Any], globals: Dict[str, Any]) -> Dict[str, Any]:
    """连接与订阅面板：每个 CloudDrive 地址一行 + 通知设置一行。"""
    cols = "130px 260px 1fr"
    rows: List[Dict[str, Any]] = []
    for index, item in enumerate(status.get("connections") or []):
        ok = bool(item.get("connected"))
        rows.append(_trow([
            _cell(_lbl(str(item.get("label") or f"CloudDrive{index + 1}"), "ok" if ok else "bad")),
            _cell({"component": "span", "props": {"class": "path"},
                   "text": str(item.get("host") or "—")}),
            _cell({"component": "span", "props": {"class": "sub"},
                   "text": f"已启用 · {'推送订阅中' if ok else '未连接'} · 消息 {int(item.get('message_count') or 0)}"}),
        ], cols))
    if not rows:
        rows.append(_trow([_cell({"component": "span", "props": {"class": "sub"},
                                  "text": "未配置地址" if status.get("enabled") else "插件未启用"})],
                          cols))
    notify_bits = [
        f"发送通知 {'开' if globals.get('notify') else '关'}",
        f"详情页只显示命中 {'开' if globals.get('notify_only_matched') else '关'}",
        f"合并相邻 {'开' if globals.get('notify_merge') else '关'}（{globals.get('notify_merge_seconds', 30)} 秒）",
        f"去抖 {globals.get('debounce_seconds', 5)} 秒",
        f"记录合并 {globals.get('merge_seconds', 2)} 秒",
    ]
    rows.append(_trow([
        _cell({"component": "span", "props": {"class": "sub"}, "text": "通知"}),
        _cell({"component": "span", "props": {"class": "sub"}, "text": " · ".join(notify_bits)}, "txt-mut"),
    ], "130px 1fr"))
    sched = "开" if globals.get("global_schedule_enabled") else "关"
    return {"component": "div", "props": {"class": "cd2strm-box"}, "content": [
        {"component": "div", "props": {"class": "cd2strm-box-hd"}, "content": [
            {"component": "b", "text": "连接与订阅"}, _sp(),
            {"component": "span", "props": {"class": "r"},
             "text": f"全局定时扫描：{sched} · 间隔 {globals.get('global_schedule_hours', 6)} 小时"}]},
        {"component": "div", "props": {"class": "cd2strm-box-bd", "style": {"padding": "0"}},
         "content": [_table(["地址", "接口", "状态"], rows, cols)]},
    ]}


# ---------------------------------------------------------------- KPI 与双流行

def _kpi(label: str, value: Any, color: str = "") -> Dict[str, Any]:
    b: Dict[str, Any] = {"component": "b", "text": f"{value:,}" if isinstance(value, int) else str(value)}
    if color:
        b["props"] = {"style": {"color": color}}
    return {"component": "div", "props": {"class": "cd2strm-kpi"},
            "content": [{"component": "span", "text": label}, b]}


def _kpis(nodes: List[Dict[str, Any]], cols: str = "repeat(8,1fr)") -> Dict[str, Any]:
    return {"component": "div", "props": {"class": "cd2strm-kpis",
                                          "style": {"gridTemplateColumns": cols}}, "content": nodes}


def _files_details(files: List[str], tone: str = "skip") -> Optional[Dict[str, Any]]:
    if not files:
        return None
    shown = files[:8]
    items = [{"component": "div", "props": {"class": "path", "title": f}, "text": f} for f in shown]
    if len(files) > len(shown):
        items.append({"component": "div", "props": {"class": "sub"},
                      "text": f"其余 {len(files) - len(shown)} 项已省略"})
    return {"component": "details", "props": {"class": "cd2strm-gwrap"}, "content": [
        {"component": "summary", "props": {"class": "sub"}, "text": f"展开 {len(files)} 条生成明细 ▾"},
        {"component": "div", "props": {"class": "cd2strm-gdet"}, "content": items},
    ]}


def _note_row(group: List[Dict[str, Any]], paired_acts: List[Dict[str, Any]]) -> Dict[str, Any]:
    cols = "108px 72px 1fr 56px"
    first = group[0]
    times = [str(r.get("time") or "") for r in group]
    rng = times[0]  # 合并组只显示最新时间戳，计数在「N 个文件」里体现，避免时间区间撑破列
    if first.get("own_move"):
        badge = _k("移入回收站", "warn")
    else:
        badge = _change_k(str(first.get("change_type") or ""))
    if len(group) == 1:
        path = str(first.get("path") or "")
        new_path = str(first.get("new_path") or "")
        if new_path and new_path != path:
            path = f"{path} → {new_path}"
        mid = _path_td(path, str(first.get("result") or ("等待处理" if not first.get("done") else "")))
    else:
        directory, _ = _split_path(str(first.get("path") or ""))
        mid = [{"component": "div", "props": {"class": "path", "title": directory},
                "text": "/".join([p for p in directory.split("/") if p][-2:]) or directory},
               {"component": "div", "props": {"class": "sub"}, "text": f"{len(group)} 个文件"}]
        mid.append(_files_details([str(r.get("path") or "") for r in group]))
    if paired_acts:
        mid.append({"component": "div", "props": {"class": "sub"}, "text": "→ 对应记录：" + _counters_text(paired_acts)})
    if not first.get("done"):
        status = {"component": "span", "props": {"class": "k warn"}, "text": "处理中"}
    elif any("失败" in str(r.get("result") or "") for r in group):
        status = {"component": "span", "props": {"class": "txt-bad"}, "text": "失败"}
    elif all(str(r.get("result") or "").startswith("跳过") for r in group):
        status = {"component": "span", "props": {"class": "txt-mut"}, "text": "跳过"}
    else:
        status = {"component": "span", "props": {"class": "txt-ok"}, "text": "成功"}
    return _trow([_cell({"component": "span", "props": {"class": "tcell"}, "text": rng}),
                  _cell(badge), _cell(mid), _cell(status)], cols)


def _act_row(group: List[Dict[str, Any]]) -> Dict[str, Any]:
    cols = "108px 72px 1fr 56px"
    first = group[0]
    times = [str(r.get("time") or "") for r in group]
    rng = times[0]  # 合并组只显最新时间戳，「N 次」在明细里体现，避免时间区间撑破列
    trig = str(first.get("trigger") or "event")
    badge = _k({"event": "事件", "manual": "手动", "schedule": "定时"}.get(trig, trig),
               "evt" if trig == "event" else "man")
    files = [f for r in group for f in (r.get("files") or [])]
    # 统一用紧凑计数文案作主行（不再用引擎 verbose summary），副行给「N 次 · 历时」或组名
    sub_bits: List[str] = []
    if len(group) > 1:
        first_s, last_s = _group_span(group)
        sub_bits.append(f"{len(group)} 次 · 历时 {abs((first_s or 0) - (last_s or 0))}s")
    rule_name = str(first.get("rule") or "").strip()
    if rule_name:
        sub_bits.append(rule_name)
    mid = [{"component": "div", "props": {"class": "path"}, "text": _counters_text(group)}]
    if sub_bits:
        mid.append({"component": "div", "props": {"class": "sub"}, "text": " · ".join(sub_bits)})
    mid.append(_files_details(files))
    bad = bool(first.get("error")) or any(int((r.get("counters") or {}).get("links_failed") or 0) for r in group)
    status = {"component": "span", "props": {"class": "txt-bad" if bad else "txt-ok"},
              "text": "出错" if bad else "完成"}
    return _trow([_cell({"component": "span", "props": {"class": "tcell"}, "text": rng}),
                  _cell(badge), _cell(mid), _cell(status)], cols)


def _pair_notes_actions(note_groups, act_groups):
    """通知组 ↔ 记录组按「同目录 + 时间相邻」配对，返回 {note_index: [act,...]}。"""
    pairs: Dict[int, List[Dict[str, Any]]] = {}
    for ni, notes in enumerate(note_groups):
        directory = _split_path(str(notes[0].get("new_path") or notes[0].get("path") or ""))[0]
        nf, nl = _group_span(notes)
        if not directory or None in (nf, nl):
            continue
        for acts in act_groups:
            if _split_path(str(acts[0].get("path") or ""))[0] != directory:
                continue
            af, al = _group_span(acts)
            if None in (af, al):
                continue
            if nf - PAIR_SLACK <= al and af - PAIR_SLACK <= nl:
                pairs.setdefault(ni, []).extend(acts)
    return pairs


def _table_section(title: str, right: str, table: Dict[str, Any], plugin_id: str = "",
                   api_token: str = "") -> Dict[str, Any]:
    head: List[Dict[str, Any]] = [{"component": "b", "text": title}]
    if right:
        head.append(_sp())
        head.append({"component": "span", "props": {"class": "r"}, "text": right})
    return {"component": "div", "props": {"class": "cd2strm-box"}, "content": [
        {"component": "div", "props": {"class": "cd2strm-box-hd"}, "content": head},
        {"component": "div", "props": {"class": "cd2strm-box-bd", "style": {"padding": "0"}},
         "content": [table]},
    ]}


# ---------------------------------------------------------------- STRM 同步目录组折叠

def _sync_fold(plugin_id: str, api_token: str, index: int, rule: SyncRule, stats: Dict[str, Any],
               events: List[Dict[str, Any]], actions: List[Dict[str, Any]], page: int, page_size: int,
               progress: Optional[Dict[str, Any]], merge_seconds: int,
               armed_keys: List[str]) -> Dict[str, Any]:
    key = str(index)
    precise = (rule.process_mode or "precise") == "precise"
    failures = _safe_count(stats, "links_failed") + _safe_count(stats, "metadata_failed")
    cleaned = (_safe_count(stats, "removed_links") + _safe_count(stats, "removed_metadata")
               + _safe_count(stats, "removed_dirs"))
    kpis = _kpis([
        _kpi("扫描媒体", _safe_count(stats, "scanned_files"), "#1677ff"),
        _kpi("新增", _safe_count(stats, "links_created"), "#389e0d"),
        _kpi("更新", _safe_count(stats, "links_updated")),
        _kpi("跳过", _safe_count(stats, "links_skipped")),
        _kpi("失败", failures, "#cf222e" if failures else "#1a7f37"),
        _kpi("元数据复制", _safe_count(stats, "metadata_copied")),
        _kpi("元数据跳过", _safe_count(stats, "metadata_skipped")),
        _kpi("清理", cleaned),
    ])
    extra: List[Dict[str, Any]] = []
    if failures:
        extra.append(_k(f"失败 {failures}", "del"))
    if has_nested_target(rule):
        extra.append({"component": "span", "props": {"class": "k del"}, "text": "目的目录在源目录内"})
    body: List[Dict[str, Any]] = [kpis]
    inner: List[Dict[str, Any]] = []
    # 「精确 · 本组定时 · 上次处理」按用户要求去掉，仅扫描时保留一个「扫描中」药丸
    if progress:
        inner.append({"component": "div", "props": {"class": "cd2strm-frow",
                                                    "style": {"marginBottom": "8px"}},
                      "content": [_lbl("扫描中", "warn")]})
    inner.append({"component": "div", "props": {"class": "cd2strm-frow", "style": {"marginBottom": "10px"}},
                  "content": [
                      {"component": "span", "props": {"class": "mono txt-mut"}, "text": f"源 {rule.media_dir or '未设置'}"},
                      {"component": "span", "props": {"class": "txt-mut"}, "text": "→"},
                      {"component": "span", "props": {"class": "mono txt-mut"}, "text": f"目的 {rule.local_dir or '未设置'}"},
                  ]})
    if progress:
        inner.append({"component": "div", "props": {"class": "cd2strm-progress", "data-pkey": key,
                                                    "style": {"marginBottom": "10px"}}, "content": [
            _progress_poller(plugin_id, api_token),
            {"component": "div", "props": {"class": "cd2strm-prog"},
             "content": [{"component": "i"}]},
            {"component": "div", "props": {"class": "cd2strm-prog-t", "style": {"fontSize": "11.5px",
                                                                                "color": MUT, "marginTop": "4px"}},
             "text": (f"扫描中 · 已处理 {progress.get('scanned', 0)} 个 · 用时 {progress.get('elapsed', 0)}s"
                      f" · 阶段 {progress.get('stage') or '准备'}")},
        ]})
    if stats.get("error"):
        inner.append({"component": "div", "props": {"class": "cd2strm-btn",
                                                    "style": {"width": "100%", "color": BAD, "borderColor": "#ffccc7",
                                                              "background": "#fff1f0", "cursor": "default"}},
                      "text": f"最近错误：{stats['error']}"})
    btns: List[Dict[str, Any]] = []
    if progress:
        btns.append(_btn(f"plugin/{plugin_id}/stop?apikey={api_token}", {"index": index}, "停止扫描"))
    btns.append(_armed_btn(f"plugin/{plugin_id}/scan?apikey={api_token}", {"index": index},
                           "立即扫描", f"scan:{index}" in armed_keys, "再次点击确认扫描", dan=False))
    btns.append(_armed_btn(f"plugin/{plugin_id}/clear?apikey={api_token}", {"index": index},
                           "清空数值", f"clear-num:{index}" in armed_keys, "再次点击确认清空", dan=False))
    btns.append(_sp())
    btns.append(_armed_btn(f"plugin/{plugin_id}/rule?apikey={api_token}",
                           {"index": index, "operation": "delete"}, "删除这一组",
                           f"rule-del:{index}" in armed_keys, "再次点击确认删除"))
    inner.append({"component": "div", "props": {"class": "cd2strm-frow"}, "content": btns})
    body.append({"component": "div", "props": {"class": "cd2strm-box-bd"}, "content": inner})
    # 双流（方案3）：操作记录 + CD2 通知，各自一张表
    note_groups = _merge_events(events, merge_seconds)
    act_groups = _merge_actions(actions, merge_seconds)
    pairs = _pair_notes_actions(note_groups, act_groups)
    total = max(len(note_groups), len(act_groups))
    page = _clamp_page(page, page_size, total)
    start = max(0, (page - 1) * page_size)
    act_win = _page_window(act_groups, page, page_size)
    note_win = _page_window(note_groups, page, page_size)
    act_rows = [_act_row(g) for g in act_win] or [_empty_row(4, "还没有操作记录：点「立即扫描」，或等 CD2 推送变更")]
    note_rows = [_note_row(g, pairs.get(start + off, [])) for off, g in enumerate(note_win)]
    if not note_rows:
        note_rows = [_empty_row(4, "暂无 CD2 通知：等云盘变更后再看，或点「刷新」重试")]
    body.append({"component": "div", "props": {"class": "cd2strm-box-bd", "style": {"padding": "0"}},
                 "content": [
                     _section_label("操作记录", f"共 {sum(len(g) for g in act_groups)} 条"),
                     _table(["时间", "触发", "处理 / 生成", "状态"], act_rows, "108px 72px 1fr 56px"),
                     _section_label("CD2 通知", f"共 {sum(len(g) for g in note_groups)} 条"),
                     _table(["时间", "类型", "路径 / 处理", "状态"], note_rows, "108px 72px 1fr 56px"),
                     _pager(plugin_id, api_token, key, page, page_size, total),
                 ]})
    return _fold_box(rule.display_name(index), extra, body, opened=True, idx=index + 1,
                     head_switch=_enable_row(plugin_id, api_token, "sync", index, rule.enabled))


def _section_label(title: str, right: str = "") -> Dict[str, Any]:
    content = [{"component": "b", "text": title}]
    if right:
        content.append(_sp())
        content.append({"component": "span", "props": {"class": "r"}, "text": right})
    return {"component": "div", "props": {"class": "cd2strm-box-hd",
                                          "style": {"borderTop": f"1px solid {BOX_BORDER}"}},
            "content": content}


def _empty_row(span: int, text: str = "暂无记录") -> Dict[str, Any]:
    del span
    return {"component": "div", "props": {"class": "cd2strm-empty"}, "text": text}


def _no_group_box(title: str, hint: str) -> Dict[str, Any]:
    """视图里一个组都没有时的兜底卡：说清下一步去哪儿配。"""
    return {"component": "div", "props": {"class": "cd2strm-box"}, "content": [
        {"component": "div", "props": {"class": "cd2strm-box-hd"},
         "content": [{"component": "b", "text": title}]},
        {"component": "div", "props": {"class": "cd2strm-empty cd2strm-empty--act"}, "text": hint},
    ]}


# ---------------------------------------------------------------- 媒体整理 / 镜像移动视图

def _organize_fold(plugin_id: str, api_token: str, index: int, rule: OrganizeRule, stats: Dict[str, Any],
                   records: List[Dict[str, Any]], hit_events: List[Dict[str, Any]], merge_seconds: int,
                   armed_keys: List[str]) -> Dict[str, Any]:
    cols = "96px 64px 1fr 200px"
    rows: List[Dict[str, Any]] = []
    for item in records:
        result = str(item.get("result") or "")
        rtext = {"success": "成功", "skipped": "跳过"}.get(result, "失败")
        rcls = "txt-ok" if result == "success" else ("txt-mut" if result == "skipped" else "txt-bad")
        rows.append(_trow([
            _cell({"component": "span", "props": {"class": "tcell"},
                   "text": str(item.get("time") or "").strip() or "—"}),
            _cell(_k({"event": "事件", "manual": "手动"}.get(str(item.get("trigger")), "手动"),
                     "evt" if item.get("trigger") == "event" else "man")),
            _cell(_path_td(str(item.get("file") or ""), str(item.get("message") or ""))),
            _cell({"component": "span", "props": {"class": rcls}, "text": rtext}),
        ], cols))
    if not rows:
        rows = [_empty_row(4)]
    body: List[Dict[str, Any]] = [{"component": "div", "props": {"class": "cd2strm-box-bd"}, "content": [
        {"component": "div", "props": {"class": "cd2strm-frow", "style": {"marginBottom": "8px"}}, "content": [
            {"component": "span", "props": {"class": "mono txt-mut"}, "text": f"源 {rule.src.strip() or '未配置'}"},
            {"component": "span", "props": {"class": "txt-mut"}, "text": "→"},
            {"component": "span", "props": {"class": "mono txt-mut"}, "text": f"目标 {rule.dst.strip() or '未配置'}"},
            {"component": "span", "props": {"class": "meta"}, "text": f"上次 {stats.get('time') or '—'}"},
        ]},
        {"component": "div", "props": {"class": "cd2strm-frow"}, "content": [
            _btn(f"plugin/{plugin_id}/organize-scan?apikey={api_token}", {"index": index}, "立即整理", "cd2strm-btn pri"),
            _sp(),
            _armed_btn(f"plugin/{plugin_id}/organize?apikey={api_token}",
                       {"operation": "delete", "index": index}, "删除这一组",
                       f"organize-del:{index}" in armed_keys, "再次点击确认删除"),
        ]},
    ]}]
    body.append({"component": "div", "props": {"class": "cd2strm-box-bd", "style": {"padding": "0"}},
                 "content": [_table(["时间", "触发", "文件 / 结果", "状态"], rows, cols)]})
    return _fold_box(rule.display_name(index), [], body, opened=True, idx=index + 1,
                     head_switch=_enable_row(plugin_id, api_token, "organize", index, rule.enabled))


def _mirror_fold(plugin_id: str, api_token: str, index: int, rule: MirrorRule, stats: Dict[str, Any],
                 records: List[Dict[str, Any]], armed_keys: List[str]) -> Dict[str, Any]:
    cols = "96px 110px 1fr 1fr"
    rows: List[Dict[str, Any]] = []
    for item in records:
        result = str(item.get("result") or "")
        if result == "success":
            badge, rcls = _k("移入回收站", "warn"), "txt-ok"
        elif result == "failed":
            badge, rcls = _k("失败", "del"), "txt-bad"
        else:
            badge, rcls = _k("跳过", "grey"), "txt-mut"
        rows.append(_trow([
            _cell({"component": "span", "props": {"class": "tcell"}, "text": str(item.get("time") or "")}),
            _cell(badge),
            _cell({"component": "span", "props": {"class": "path", "title": str(item.get("path") or "")},
                   "text": str(item.get("path") or "")}),
            _cell({"component": "span", "props": {"class": "path", "title": str(item.get("target") or "")},
                   "text": str(item.get("target") or "—")}),
        ], cols))
    if not rows:
        rows = [_empty_row(4)]
    body: List[Dict[str, Any]] = [{"component": "div", "props": {"class": "cd2strm-box-bd"}, "content": [
        {"component": "div", "props": {"class": "cd2strm-frow", "style": {"marginBottom": "8px"}}, "content": [
            {"component": "span", "props": {"class": "mono txt-mut"},
             "text": f"监听 {rule.path1.strip() or '未配置'} · 镜像 {rule.path2.strip() or '未配置'} · 回收站 {rule.path3.strip() or '未配置'}"},
        ]},
        {"component": "div", "props": {"class": "cd2strm-frow"}, "content": [
            _sp(),
            _armed_btn(f"plugin/{plugin_id}/mirror?apikey={api_token}",
                       {"index": index, "operation": "delete"}, "删除这一组",
                       f"mirror-del:{index}" in armed_keys, "再次点击确认删除"),
        ]},
    ]}]
    body.append({"component": "div", "props": {"class": "cd2strm-box-bd", "style": {"padding": "0"}},
                 "content": [_table(["时间", "变更", "路径", "新路径"], rows, cols)]})
    return _fold_box(rule.display_name(index), [], body, opened=True, idx=index + 1,
                     head_switch=_enable_row(plugin_id, api_token, "mirror", index, rule.enabled))


def _unmatched_box(plugin_id: str, api_token: str, others: List[Dict[str, Any]], page: int,
                   page_size: int, ignored_count: int, excluded_count: int) -> Dict[str, Any]:
    cols = "96px 72px 1fr 200px"
    total = len(others)
    page = _clamp_page(page, page_size, total)
    window = _page_window(others, page, page_size)
    reason_map = {"whitelist_miss": "后缀未匹配", "internal": "插件自身生成（回声）", "rule_miss": "未命中任何源目录"}
    rows: List[Dict[str, Any]] = []
    for item in window:
        category = str(item.get("category") or ("internal" if item.get("internal") else "rule_miss"))
        rows.append(_trow([
            _cell({"component": "span", "props": {"class": "tcell"}, "text": str(item.get("time") or "")}),
            _cell(_change_k(str(item.get("change_type") or ""))),
            _cell({"component": "span", "props": {"class": "path", "title": str(item.get("path") or "")},
                   "text": str(item.get("path") or "")}),
            _cell({"component": "span", "props": {"class": "sub"},
                   "text": str(item.get("reason") or reason_map.get(category, category))}),
        ], cols))
    if not rows:
        rows = [_empty_row(4)]
    right_bits = ["不属于任何目录组的变更"]
    if ignored_count:
        right_bits.append(f"累计 {ignored_count} 条")
    if excluded_count:
        right_bits.append(f"排除目录 {excluded_count} 条")
    return {"component": "div", "props": {"class": "cd2strm-box"}, "content": [
        {"component": "div", "props": {"class": "cd2strm-box-hd"}, "content": [
            {"component": "b", "text": "未匹配通知"}, _sp(),
            {"component": "span", "props": {"class": "r"}, "text": " · ".join(right_bits)}]},
        {"component": "div", "props": {"class": "cd2strm-box-bd", "style": {"padding": "0"}},
         "content": [_table(["时间", "类型", "路径", "原因"], rows, cols),
                     _pager(plugin_id, api_token, "other", page, page_size, total)]},
    ]}


def build_page(
    plugin_id: str,
    api_token: str,
    status: Dict[str, Any],
    rules: List[SyncRule],
    rule_stats: Dict[str, Dict[str, Any]],
    events: List[Dict[str, Any]],
    actions: List[Dict[str, Any]],
    display: Dict[str, Any],
    others: Optional[List[Dict[str, Any]]] = None,
    ignored_count: int = 0,
    excluded_count: int = 0,
    progress: Optional[Dict[str, Dict[str, Any]]] = None,
    view: str = "sync",
    organize_rules: Optional[List[OrganizeRule]] = None,
    organize_status: Optional[Dict[str, Any]] = None,
    organize_records: Optional[List[Dict[str, Any]]] = None,
    mirror_rules: Optional[List[MirrorRule]] = None,
    mirror_status: Optional[Dict[str, Any]] = None,
    mirror_records: Optional[List[Dict[str, Any]]] = None,
    armed_keys: Optional[List[str]] = None,
    globals: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """构建插件详情页（方案A GitHub 式）。globals 由 get_page 传入全局配置。"""
    globals = globals or {}
    page_size = max(5, min(_int(display.get("page_size"), 5) or 5, 100))
    merge_seconds = max(0, min(_int(display.get("merge_seconds"), 0), 3600))
    organize_rules = organize_rules or []
    organize_records = organize_records or []
    mirror_rules = mirror_rules or []
    mirror_records = mirror_records or []
    armed_keys = armed_keys or []
    progress = progress or {}
    raw_pages = display.get("pages")
    pages = raw_pages if isinstance(raw_pages, dict) else {}

    if view == "organize":
        os_ = organize_status or {}
        badges = [_lbl("已启用" if os_.get("organize_enabled") else "未启用",
                       "ok" if os_.get("organize_enabled") else "off"),
                  _lbl("完成后通知 开" if os_.get("notify") else "完成后通知 关",
                       "ok" if os_.get("notify") else "off")]
        meta = f"收到通知 {os_.get('accepted', 0)} · 整理记录 {os_.get('record_count', 0)} 条"
        blocks = _page_menu(plugin_id, api_token, "organize", status, armed_keys, meta, badges)
        failed = sum(_safe_count(s, "failed") for s in (os_.get("stats") or {}).values())
        blocks.append(_table_status_box("整理状态", [
            _kpi("收到通知", os_.get("accepted", 0)),
            _kpi("待整理", os_.get("pending", 0)),
            _kpi("正在整理", os_.get("running", 0)),
            _kpi("整理记录", os_.get("record_count", 0)),
            _kpi("失败", failed, "#cf222e" if failed else "#1a7f37"),
        ], "整理链 MoviePilot TransferChain · 通知来源与 STRM 同步共用", cols=5))
        for index, rule in enumerate(organize_rules):
            blocks.append(_organize_fold(
                plugin_id, api_token, index, rule,
                (os_.get("stats") or {}).get(str(index), {}),
                [r for r in organize_records if r.get("rule_index") == index],
                [e for e in (os_.get("events") or []) if e.get("rule_index") == index],
                merge_seconds, armed_keys))
        if not organize_rules:
            blocks.append(_no_group_box(
                "整理组",
                "还没有整理组：在插件「配置」→「配置 · 整理」里新建，"
                "源目录填 CD2 通知落地的目录，目标目录要和 MoviePilot「目录配置」的 library_path 一致",
            ))
        blocks.append(_unmatched_ignored_box(os_.get("ignored") or [], "未匹配的整理通知"))
        blocks.append(_style_block())
        return [{"component": "div", "props": {"class": "cd2strm-page"}, "content": blocks}]

    if view == "mirror":
        ms = mirror_status or {}
        dry = bool(ms.get("dry_run", True))
        badges = [_lbl("已启用" if ms.get("enabled") else "已停用", "ok" if ms.get("enabled") else "off"),
                  _lbl("预演模式（不移动文件）" if dry else "正式执行（会移动文件）", "warn" if dry else "bad")]
        meta = f"受理通知 {ms.get('accepted', 0)} · 移动 {ms.get('moved_files', 0) + ms.get('moved_dirs', 0)} 项"
        blocks = _page_menu(plugin_id, api_token, "mirror", status, armed_keys, meta, badges)
        blocks.append(_table_status_box("镜像状态", [
            _kpi("受理通知", ms.get("accepted", 0)),
            _kpi("移动文件", ms.get("moved_files", 0), "#389e0d"),
            _kpi("移动目录", ms.get("moved_dirs", 0)),
            _kpi("保护跳过", ms.get("protected", 0)),
            _kpi("失败", ms.get("failed", 0), "#cf222e" if ms.get("failed") else "#1a7f37"),
            _kpi("通知", "开" if ms.get("notify") else "关"),
        ], "监听目录里删除什么，就把镜像目录里对应的对象移到回收站", cols=6))
        for index, rule in enumerate(mirror_rules):
            blocks.append(_mirror_fold(
                plugin_id, api_token, index, rule,
                (ms.get("stats") or {}).get(str(index), {}),
                [r for r in mirror_records if r.get("rule_index") == index], armed_keys))
        if not mirror_rules:
            blocks.append(_no_group_box(
                "镜像组",
                "还没有镜像组：在插件「配置」→「配置 · 镜像」里新建，"
                "监听目录填 strm 侧目录，镜像目录填云盘媒体目录，回收站填要移入的目录",
            ))
        blocks.append(_unmatched_ignored_box(ms.get("ignored") or [], "未匹配的镜像通知"))
        blocks.append(_style_block())
        return [{"component": "div", "props": {"class": "cd2strm-page"}, "content": blocks}]

    # ---- STRM 同步视图 ----
    badges = [_lbl("运行中" if status.get("enabled") else "已停用", "ok" if status.get("enabled") else "off")]
    if status.get("connected"):
        badges.append(_lbl("已连接", "ok"))
    meta = f"上次处理 {status.get('last_message_at') or '—'}"
    blocks = _page_menu(plugin_id, api_token, "sync", status, armed_keys, meta, badges)
    blocks.append(_connection_box(status, globals))
    for index, rule in enumerate(rules):
        key = str(index)
        blocks.append(_sync_fold(
            plugin_id, api_token, index, rule, rule_stats.get(key, {}),
            [e for e in events if e.get("rule_index") == index],
            [a for a in actions if a.get("rule_index") == index],
            _int(pages.get(key), 1) or 1, page_size, progress.get(key), merge_seconds, armed_keys))
    if others:
        blocks.append(_unmatched_box(plugin_id, api_token, others, _int(pages.get("other"), 1) or 1,
                                     page_size, ignored_count, excluded_count))
    blocks.append(_style_block())
    return [{"component": "div", "props": {"class": "cd2strm-page"}, "content": blocks}]


def _table_status_box(title: str, kpi_nodes: List[Dict[str, Any]], right: str, cols: int) -> Dict[str, Any]:
    return {"component": "div", "props": {"class": "cd2strm-box"}, "content": [
        {"component": "div", "props": {"class": "cd2strm-box-hd"}, "content": [
            {"component": "b", "text": title}, _sp(),
            {"component": "span", "props": {"class": "r"}, "text": right}]},
        _kpis(kpi_nodes, f"repeat({cols},1fr)"),
    ]}


def _unmatched_ignored_box(ignored: List[Dict[str, Any]], title: str) -> Dict[str, Any]:
    cols = "96px 72px 1fr 200px"
    rows: List[Dict[str, Any]] = []
    for item in ignored[-50:]:
        rows.append(_trow([
            _cell({"component": "span", "props": {"class": "tcell"}, "text": str(item.get("time") or "")}),
            _cell(_change_k(str(item.get("change_type") or ""))),
            _cell({"component": "span", "props": {"class": "path", "title": str(item.get("path") or "")},
                   "text": str(item.get("path") or "")}),
            _cell({"component": "span", "props": {"class": "sub"}, "text": str(item.get("reason") or "")}),
        ], cols))
    if not rows:
        rows = [_empty_row(4)]
    return {"component": "div", "props": {"class": "cd2strm-box"}, "content": [
        {"component": "div", "props": {"class": "cd2strm-box-hd"}, "content": [
            {"component": "b", "text": title}, _sp(),
            {"component": "span", "props": {"class": "r"}, "text": f"{len(ignored)} 条"}]},
        {"component": "div", "props": {"class": "cd2strm-box-bd", "style": {"padding": "0"}},
         "content": [_table(["时间", "变更", "路径", "原因"], rows, cols)]},
    ]}
