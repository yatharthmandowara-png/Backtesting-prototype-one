<!DOCTYPE html>

<html class="dark" lang="en"><head>
<meta charset="utf-8"/>
<meta content="width=device-width, initial-scale=1.0" name="viewport"/>
<title>QuantTerminal | Institutional v2.4</title>
<script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&amp;family=JetBrains+Mono:wght@400;600&amp;family=Geist:wght@500;600&amp;display=swap" rel="stylesheet"/>
<link href="https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&amp;display=swap" rel="stylesheet"/>
<link href="https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&amp;display=swap" rel="stylesheet"/>
<script id="tailwind-config">
      tailwind.config = {
        darkMode: "class",
        theme: {
          extend: {
            "colors": {
                    "surface-variant": "#353437",
                    "primary": "#adc6ff",
                    "inverse-surface": "#e5e1e4",
                    "surface-container-high": "#2a2a2c",
                    "on-primary-fixed": "#001a42",
                    "surface-container-highest": "#353437",
                    "outline-variant": "#424754",
                    "on-primary": "#002e6a",
                    "background": "#131315",
                    "surface-dim": "#131315",
                    "surface-container-low": "#1c1b1d",
                    "primary-fixed": "#d8e2ff",
                    "on-secondary-container": "#00311f",
                    "secondary-fixed-dim": "#4edea3",
                    "inverse-primary": "#005ac2",
                    "on-secondary-fixed": "#002113",
                    "secondary-container": "#00a572",
                    "on-background": "#e5e1e4",
                    "surface-container": "#201f22",
                    "surface-bright": "#39393b",
                    "on-secondary-fixed-variant": "#005236",
                    "on-error": "#690005",
                    "on-primary-container": "#00285d",
                    "on-tertiary-fixed": "#410004",
                    "on-primary-fixed-variant": "#004395",
                    "on-error-container": "#ffdad6",
                    "error-container": "#93000a",
                    "tertiary-fixed-dim": "#ffb3ad",
                    "inverse-on-surface": "#313032",
                    "surface": "#131315",
                    "secondary-fixed": "#6ffbbe",
                    "primary-container": "#4d8eff",
                    "on-surface-variant": "#c2c6d6",
                    "tertiary-container": "#ff5451",
                    "on-tertiary-fixed-variant": "#930013",
                    "surface-tint": "#adc6ff",
                    "error": "#ffb4ab",
                    "tertiary": "#ffb3ad",
                    "outline": "#8c909f",
                    "primary-fixed-dim": "#adc6ff",
                    "on-secondary": "#003824",
                    "tertiary-fixed": "#ffdad7",
                    "on-tertiary-container": "#5c0008",
                    "secondary": "#4edea3",
                    "on-tertiary": "#68000a",
                    "surface-container-lowest": "#0e0e10",
                    "on-surface": "#e5e1e4"
            },
            "borderRadius": {
                    "DEFAULT": "0.125rem",
                    "lg": "0.25rem",
                    "xl": "0.5rem",
                    "full": "0.75rem"
            },
            "spacing": {
                    "unit": "4px",
                    "max-content-width": "1600px",
                    "table-cell-padding": "8px 12px",
                    "sidebar-width": "240px",
                    "element-gap": "12px",
                    "container-padding": "24px"
            },
            "fontFamily": {
                    "headline-md": ["Geist"],
                    "data-mono": ["JetBrains Mono"],
                    "display-lg": ["Geist"],
                    "data-mono-bold": ["JetBrains Mono"],
                    "body-sm": ["Inter"],
                    "label-caps": ["Inter"],
                    "body-xs": ["Inter"]
            },
            "fontSize": {
                    "headline-md": ["20px", {"lineHeight": "28px", "letterSpacing": "-0.01em", "fontWeight": "500"}],
                    "data-mono": ["13px", {"lineHeight": "18px", "letterSpacing": "-0.01em", "fontWeight": "400"}],
                    "display-lg": ["30px", {"lineHeight": "36px", "letterSpacing": "-0.02em", "fontWeight": "600"}],
                    "data-mono-bold": ["13px", {"lineHeight": "18px", "fontWeight": "600"}],
                    "body-sm": ["14px", {"lineHeight": "20px", "fontWeight": "400"}],
                    "label-caps": ["11px", {"lineHeight": "16px", "letterSpacing": "0.05em", "fontWeight": "600"}],
                    "body-xs": ["12px", {"lineHeight": "16px", "fontWeight": "400"}]
            }
          },
        },
      }
    </script>
<style>
        body {
            background-color: #131315;
            color: #e5e1e4;
            overflow-x: hidden;
            -webkit-font-smoothing: antialiased;
        }
        .custom-scrollbar::-webkit-scrollbar {
            width: 4px;
            height: 4px;
        }
        .custom-scrollbar::-webkit-scrollbar-track {
            background: #1c1b1d;
        }
        .custom-scrollbar::-webkit-scrollbar-thumb {
            background: #353437;
            border-radius: 2px;
        }
        .grid-lines {
            background-image: linear-gradient(to right, #27272a 1px, transparent 1px),
                              linear-gradient(to bottom, #27272a 1px, transparent 1px);
            background-size: 40px 40px;
        }
        .heatmap-cell {
            transition: all 0.2s ease;
        }
        .heatmap-cell:hover {
            filter: brightness(1.2);
            transform: scale(1.05);
            z-index: 10;
        }
    </style>
</head>
<body class="font-body-sm selection:bg-primary/30">
<!-- SideNavBar (Persistent) -->
<aside class="w-[240px] h-screen fixed left-0 top-0 bg-surface-container-low border-r border-outline-variant flex flex-col py-container-padding z-50">
<div class="px-6 mb-8">
<h1 class="text-headline-md font-headline-md text-primary tracking-tight">QuantTerminal</h1>
<p class="text-on-surface-variant font-label-caps text-[10px] mt-1 opacity-70">INSTITUTIONAL V2.4</p>
</div>
<nav class="flex-1 px-3 space-y-1">
<!-- Dashboard Active -->
<div class="flex items-center gap-3 px-3 py-2 text-primary font-bold bg-surface-variant/30 rounded cursor-pointer active:scale-95 transition-all">
<span class="material-symbols-outlined text-[20px]">dashboard</span>
<span class="text-body-sm">Dashboard</span>
</div>
<div class="flex items-center gap-3 px-3 py-2 text-on-surface-variant font-body-sm hover:bg-surface-variant/50 rounded transition-colors duration-150 cursor-pointer active:scale-95">
<span class="material-symbols-outlined text-[20px]">account_tree</span>
<span class="text-body-sm">Strategies</span>
</div>
<div class="flex items-center gap-3 px-3 py-2 text-on-surface-variant font-body-sm hover:bg-surface-variant/50 rounded transition-colors duration-150 cursor-pointer active:scale-95">
<span class="material-symbols-outlined text-[20px]">history</span>
<span class="text-body-sm">Backtests</span>
</div>
<div class="flex items-center gap-3 px-3 py-2 text-on-surface-variant font-body-sm hover:bg-surface-variant/50 rounded transition-colors duration-150 cursor-pointer active:scale-95">
<span class="material-symbols-outlined text-[20px]">analytics</span>
<span class="text-body-sm">Analytics</span>
</div>
<div class="flex items-center gap-3 px-3 py-2 text-on-surface-variant font-body-sm hover:bg-surface-variant/50 rounded transition-colors duration-150 cursor-pointer active:scale-95">
<span class="material-symbols-outlined text-[20px]">query_stats</span>
<span class="text-body-sm">Risk</span>
</div>
<div class="flex items-center gap-3 px-3 py-2 text-on-surface-variant font-body-sm hover:bg-surface-variant/50 rounded transition-colors duration-150 cursor-pointer active:scale-95">
<span class="material-symbols-outlined text-[20px]">swap_horiz</span>
<span class="text-body-sm">Trades</span>
</div>
<div class="flex items-center gap-3 px-3 py-2 text-on-surface-variant font-body-sm hover:bg-surface-variant/50 rounded transition-colors duration-150 cursor-pointer active:scale-95">
<span class="material-symbols-outlined text-[20px]">assessment</span>
<span class="text-body-sm">Reports</span>
</div>
</nav>
<div class="mt-auto px-3 space-y-1">
<div class="flex items-center gap-3 px-3 py-2 text-on-surface-variant font-body-sm hover:bg-surface-variant/50 rounded transition-colors duration-150 cursor-pointer active:scale-95">
<span class="material-symbols-outlined text-[20px]">settings</span>
<span class="text-body-sm">Settings</span>
</div>
<div class="flex items-center gap-3 px-3 py-2 text-on-surface-variant font-body-sm hover:bg-surface-variant/50 rounded transition-colors duration-150 cursor-pointer active:scale-95">
<span class="material-symbols-outlined text-[20px]">help_outline</span>
<span class="text-body-sm">Support</span>
</div>
<div class="pt-6 px-3 flex items-center gap-3">
<div class="w-8 h-8 rounded bg-primary-container flex items-center justify-center text-on-primary-container font-bold text-xs">JD</div>
<div class="flex flex-col">
<span class="text-xs font-bold">John Doe</span>
<span class="text-[10px] text-on-surface-variant">Admin Pool</span>
</div>
</div>
</div>
</aside>
<!-- Main Content Shell -->
<main class="ml-[240px] min-h-screen flex flex-col">
<!-- TopAppBar -->
<header class="h-16 sticky top-0 right-0 bg-surface border-b border-outline-variant flex items-center justify-between px-container-padding z-40">
<div class="flex items-center gap-4">
<div class="bg-surface-container flex items-center px-3 py-1.5 rounded-lg border border-outline-variant w-80 group focus-within:border-primary transition-all">
<span class="material-symbols-outlined text-on-surface-variant text-[20px] group-focus-within:text-primary">search</span>
<input class="bg-transparent border-none focus:ring-0 text-body-sm w-full placeholder:text-on-surface-variant/50" placeholder="Search strategy or ticker..." type="text"/>
</div>
</div>
<div class="flex items-center gap-4">
<div class="flex items-center gap-1 bg-surface-container rounded-lg p-1 border border-outline-variant">
<button class="px-4 py-1.5 bg-secondary text-on-secondary text-label-caps rounded transition-all active:scale-95">Execute</button>
<button class="px-4 py-1.5 bg-surface-variant text-on-surface-variant text-label-caps rounded transition-all hover:bg-error/20 hover:text-error active:scale-95">Stop</button>
</div>
<div class="h-6 w-px bg-outline-variant mx-2"></div>
<button class="p-2 text-on-surface-variant hover:text-primary transition-all relative">
<span class="material-symbols-outlined">notifications</span>
<span class="absolute top-2 right-2 w-2 h-2 bg-error rounded-full"></span>
</button>
<button class="p-2 text-on-surface-variant hover:text-primary transition-all">
<span class="material-symbols-outlined">sensors</span>
</button>
</div>
</header>
<!-- Dashboard Canvas -->
<div class="p-6 space-y-6">
<!-- Global KPI Belt -->
<div class="grid grid-cols-6 gap-4">
<!-- KPI Card: Net Profit -->
<div class="bg-surface-container-low border border-outline-variant p-4 flex flex-col gap-2">
<div class="flex justify-between items-center">
<span class="text-label-caps text-on-surface-variant opacity-70">NET PROFIT</span>
<span class="material-symbols-outlined text-secondary text-[16px]">trending_up</span>
</div>
<div class="text-display-lg font-data-mono text-primary">$1,248.5K</div>
<div class="flex items-center gap-2">
<div class="flex-1 h-6 bg-surface-variant/20 rounded relative overflow-hidden">
<svg class="w-full h-full" preserveaspectratio="none" viewbox="0 0 100 30">
<path d="M0,25 L10,22 L20,28 L30,15 L40,18 L50,10 L60,12 L70,5 L80,8 L90,2 L100,5" fill="none" stroke="#4edea3" stroke-width="2"></path>
</svg>
</div>
<span class="text-data-mono text-secondary text-xs">+12.4%</span>
</div>
</div>
<!-- KPI Card: Annual Return -->
<div class="bg-surface-container-low border border-outline-variant p-4 flex flex-col gap-2">
<div class="flex justify-between items-center">
<span class="text-label-caps text-on-surface-variant opacity-70">ANNUAL RETURN</span>
<span class="material-symbols-outlined text-secondary text-[16px]">equalizer</span>
</div>
<div class="text-display-lg font-data-mono text-on-surface">32.8%</div>
<div class="flex items-center gap-2">
<div class="flex-1 h-6 bg-surface-variant/20 rounded relative overflow-hidden">
<svg class="w-full h-full" preserveaspectratio="none" viewbox="0 0 100 30">
<path d="M0,20 L20,15 L40,22 L60,10 L80,12 L100,5" fill="none" stroke="#4edea3" stroke-width="2"></path>
</svg>
</div>
<span class="text-data-mono text-secondary text-xs">+2.1%</span>
</div>
</div>
<!-- KPI Card: Sharpe Ratio -->
<div class="bg-surface-container-low border border-outline-variant p-4 flex flex-col gap-2">
<div class="flex justify-between items-center">
<span class="text-label-caps text-on-surface-variant opacity-70">SHARPE RATIO</span>
<span class="material-symbols-outlined text-primary text-[16px]">insights</span>
</div>
<div class="text-display-lg font-data-mono text-on-surface">2.41</div>
<div class="flex items-center gap-1 text-data-mono text-[10px] text-on-surface-variant uppercase">Institutional Benchmark: 1.8</div>
</div>
<!-- KPI Card: Max Drawdown -->
<div class="bg-surface-container-low border border-outline-variant p-4 flex flex-col gap-2">
<div class="flex justify-between items-center">
<span class="text-label-caps text-on-surface-variant opacity-70">MAX DRAWDOWN</span>
<span class="material-symbols-outlined text-error text-[16px]">warning</span>
</div>
<div class="text-display-lg font-data-mono text-error">-8.24%</div>
<div class="flex items-center gap-2">
<div class="flex-1 h-6 bg-surface-variant/20 rounded relative overflow-hidden">
<svg class="w-full h-full" preserveaspectratio="none" viewbox="0 0 100 30">
<path d="M0,5 L20,8 L40,5 L60,25 L80,22 L100,28" fill="none" stroke="#ffb4ab" stroke-width="2"></path>
</svg>
</div>
<span class="text-data-mono text-error text-xs">Peak-to-Trough</span>
</div>
</div>
<!-- KPI Card: Win Rate -->
<div class="bg-surface-container-low border border-outline-variant p-4 flex flex-col gap-2">
<div class="flex justify-between items-center">
<span class="text-label-caps text-on-surface-variant opacity-70">WIN RATE</span>
<span class="material-symbols-outlined text-on-surface-variant text-[16px]">check_circle</span>
</div>
<div class="text-display-lg font-data-mono text-on-surface">64.2%</div>
<div class="w-full bg-surface-variant h-1.5 rounded-full overflow-hidden mt-2">
<div class="bg-primary h-full" style="width: 64.2%"></div>
</div>
</div>
<!-- KPI Card: Profit Factor -->
<div class="bg-surface-container-low border border-outline-variant p-4 flex flex-col gap-2">
<div class="flex justify-between items-center">
<span class="text-label-caps text-on-surface-variant opacity-70">PROFIT FACTOR</span>
<span class="material-symbols-outlined text-on-surface-variant text-[16px]">balance</span>
</div>
<div class="text-display-lg font-data-mono text-on-surface">1.82</div>
<div class="text-[10px] text-on-surface-variant uppercase font-label-caps mt-1">Net Gain vs Loss Ratio</div>
</div>
</div>
<!-- Middle Pane: Hero Chart & Strategy Settings -->
<div class="grid grid-cols-12 gap-6">
<!-- Equity Curve (2/3 width) -->
<div class="col-span-8 bg-surface-container border border-outline-variant rounded flex flex-col overflow-hidden h-[480px]">
<div class="p-4 border-b border-outline-variant flex justify-between items-center bg-surface-container-high/50">
<div class="flex items-center gap-3">
<h2 class="text-label-caps font-bold">CUMULATIVE RETURN (EQUITY CURVE)</h2>
<div class="flex items-center gap-2 ml-4">
<span class="w-2 h-2 rounded-full bg-primary"></span>
<span class="text-[10px] text-on-surface-variant">STRATEGY v2.4</span>
</div>
<div class="flex items-center gap-2">
<span class="w-2 h-2 rounded-full bg-outline"></span>
<span class="text-[10px] text-on-surface-variant">S&amp;P 500 (BENCHMARK)</span>
</div>
</div>
<div class="flex gap-1">
<button class="px-2 py-1 text-[10px] bg-surface-variant rounded border border-outline-variant hover:text-primary">1D</button>
<button class="px-2 py-1 text-[10px] bg-surface-variant rounded border border-outline-variant hover:text-primary">1W</button>
<button class="px-2 py-1 text-[10px] bg-primary text-on-primary rounded border border-primary">1M</button>
<button class="px-2 py-1 text-[10px] bg-surface-variant rounded border border-outline-variant hover:text-primary">YTD</button>
<button class="px-2 py-1 text-[10px] bg-surface-variant rounded border border-outline-variant hover:text-primary">ALL</button>
</div>
</div>
<div class="flex-1 relative p-4 grid-lines overflow-hidden">
<svg class="w-full h-full" preserveaspectratio="none" viewbox="0 0 1000 400">
<defs>
<lineargradient id="equityGradient" x1="0" x2="0" y1="0" y2="1">
<stop offset="0%" stop-color="#adc6ff" stop-opacity="0.3"></stop>
<stop offset="100%" stop-color="#adc6ff" stop-opacity="0"></stop>
</lineargradient>
</defs>
<!-- Benchmark -->
<path d="M0,350 L100,340 L200,345 L300,330 L400,335 L500,320 L600,310 L700,325 L800,300 L900,310 L1000,290" fill="none" stroke="#8c909f" stroke-dasharray="4" stroke-width="1.5"></path>
<!-- Strategy -->
<path d="M0,380 L50,370 L100,365 L150,330 L200,320 L250,280 L300,295 L350,240 L400,250 L450,210 L500,190 L550,220 L600,150 L650,165 L700,110 L750,130 L800,80 L850,95 L900,40 L950,55 L1000,20" fill="url(#equityGradient)"></path>
<path d="M0,380 L50,370 L100,365 L150,330 L200,320 L250,280 L300,295 L350,240 L400,250 L450,210 L500,190 L550,220 L600,150 L650,165 L700,110 L750,130 L800,80 L850,95 L900,40 L950,55 L1000,20" fill="none" stroke="#adc6ff" stroke-width="2.5"></path>
</svg>
<!-- Tooltip Placeholder -->
<div class="absolute top-24 left-1/2 -translate-x-1/2 p-3 bg-surface-container-highest border border-outline shadow-xl rounded flex flex-col gap-1 z-10 pointer-events-none">
<span class="text-[10px] text-on-surface-variant">OCT 14, 2023 15:45</span>
<div class="flex items-center justify-between gap-8">
<span class="text-xs">Equity</span>
<span class="text-data-mono-bold text-primary">$1,142,492</span>
</div>
<div class="flex items-center justify-between gap-8 border-t border-outline-variant pt-1 mt-1">
<span class="text-xs">Drawdown</span>
<span class="text-data-mono text-error">-1.42%</span>
</div>
</div>
</div>
</div>
<!-- Right Sidebar: Parameters & Benchmark (1/3 width) -->
<div class="col-span-4 flex flex-col gap-6">
<div class="bg-surface-container border border-outline-variant rounded p-4 flex flex-col h-full">
<h2 class="text-label-caps font-bold mb-4 flex items-center gap-2">
<span class="material-symbols-outlined text-[18px]">tune</span>
                            STRATEGY PARAMETERS
                        </h2>
<div class="space-y-3 custom-scrollbar overflow-y-auto max-h-[160px]">
<div class="flex justify-between items-center p-2 bg-surface-container-low rounded border border-outline-variant/30">
<span class="text-xs text-on-surface-variant">EMA_LONG_WINDOW</span>
<span class="text-data-mono font-bold bg-surface-variant/40 px-2 py-0.5 rounded">200</span>
</div>
<div class="flex justify-between items-center p-2 bg-surface-container-low rounded border border-outline-variant/30">
<span class="text-xs text-on-surface-variant">RSI_OVERBOUGHT</span>
<span class="text-data-mono font-bold bg-surface-variant/40 px-2 py-0.5 rounded">74.5</span>
</div>
<div class="flex justify-between items-center p-2 bg-surface-container-low rounded border border-outline-variant/30">
<span class="text-xs text-on-surface-variant">VOLATILITY_CAP</span>
<span class="text-data-mono font-bold bg-surface-variant/40 px-2 py-0.5 rounded">0.18</span>
</div>
<div class="flex justify-between items-center p-2 bg-surface-container-low rounded border border-outline-variant/30">
<span class="text-xs text-on-surface-variant">MAX_LEVERAGE</span>
<span class="text-data-mono font-bold bg-surface-variant/40 px-2 py-0.5 rounded">2.5x</span>
</div>
</div>
<div class="mt-auto pt-6 border-t border-outline-variant">
<h2 class="text-label-caps font-bold mb-4">PERFORMANCE VS BENCHMARK</h2>
<div class="space-y-4">
<div class="flex flex-col gap-1">
<div class="flex justify-between text-[10px] text-on-surface-variant">
<span>Strategy v2.4</span>
<span class="text-primary font-data-mono-bold">32.8%</span>
</div>
<div class="w-full bg-surface-variant h-2 rounded-full overflow-hidden">
<div class="bg-primary h-full" style="width: 82%"></div>
</div>
</div>
<div class="flex flex-col gap-1">
<div class="flex justify-between text-[10px] text-on-surface-variant">
<span>S&amp;P 500 ETF</span>
<span class="text-on-surface font-data-mono-bold">14.2%</span>
</div>
<div class="w-full bg-surface-variant h-2 rounded-full overflow-hidden">
<div class="bg-outline h-full" style="width: 35.5%"></div>
</div>
</div>
<div class="flex flex-col gap-1">
<div class="flex justify-between text-[10px] text-on-surface-variant">
<span>Alpha (Excess)</span>
<span class="text-secondary font-data-mono-bold">+18.6%</span>
</div>
<div class="w-full bg-surface-variant h-2 rounded-full overflow-hidden">
<div class="bg-secondary h-full" style="width: 46.5%"></div>
</div>
</div>
</div>
</div>
</div>
</div>
</div>
<!-- Bottom Row: Multi-metric Analysis -->
<div class="grid grid-cols-12 gap-6 h-[280px]">
<!-- Monthly Returns Heatmap -->
<div class="col-span-5 bg-surface-container border border-outline-variant rounded p-4 overflow-hidden flex flex-col">
<h2 class="text-label-caps font-bold mb-3 flex justify-between items-center">
                        MONTHLY RETURNS (%)
                        <span class="text-[10px] text-on-surface-variant">TRAILING 24M</span>
</h2>
<div class="flex-1 grid grid-cols-12 gap-1 text-[10px] font-data-mono">
<!-- Header Labels -->
<div class="col-span-1"></div>
<div class="text-center opacity-60">J</div><div class="text-center opacity-60">F</div><div class="text-center opacity-60">M</div>
<div class="text-center opacity-60">A</div><div class="text-center opacity-60">M</div><div class="text-center opacity-60">J</div>
<div class="text-center opacity-60">J</div><div class="text-center opacity-60">A</div><div class="text-center opacity-60">S</div>
<div class="text-center opacity-60">O</div><div class="text-center opacity-60">N</div><div class="text-center opacity-60">D</div>
<!-- Row 2023 -->
<div class="flex items-center opacity-60">2023</div>
<div class="heatmap-cell bg-secondary/80 rounded h-full flex items-center justify-center text-on-secondary-container">1.2</div>
<div class="heatmap-cell bg-secondary/40 rounded h-full flex items-center justify-center text-on-secondary-container">0.4</div>
<div class="heatmap-cell bg-error/40 rounded h-full flex items-center justify-center text-on-error-container">-0.8</div>
<div class="heatmap-cell bg-secondary/90 rounded h-full flex items-center justify-center text-on-secondary-container">2.5</div>
<div class="heatmap-cell bg-secondary/30 rounded h-full flex items-center justify-center text-on-secondary-container">0.2</div>
<div class="heatmap-cell bg-secondary/70 rounded h-full flex items-center justify-center text-on-secondary-container">1.8</div>
<div class="heatmap-cell bg-secondary/50 rounded h-full flex items-center justify-center text-on-secondary-container">0.9</div>
<div class="heatmap-cell bg-error/70 rounded h-full flex items-center justify-center text-on-error-container">-1.4</div>
<div class="heatmap-cell bg-secondary/85 rounded h-full flex items-center justify-center text-on-secondary-container">3.1</div>
<div class="heatmap-cell bg-secondary/40 rounded h-full flex items-center justify-center text-on-secondary-container">0.6</div>
<div class="heatmap-cell bg-secondary/95 rounded h-full flex items-center justify-center text-on-secondary-container">4.8</div>
<div class="heatmap-cell bg-secondary/60 rounded h-full flex items-center justify-center text-on-secondary-container">1.4</div>
<!-- Row 2024 -->
<div class="flex items-center opacity-60">2024</div>
<div class="heatmap-cell bg-secondary/90 rounded h-full flex items-center justify-center text-on-secondary-container">2.8</div>
<div class="heatmap-cell bg-secondary/70 rounded h-full flex items-center justify-center text-on-secondary-container">1.5</div>
<div class="heatmap-cell bg-secondary/85 rounded h-full flex items-center justify-center text-on-secondary-container">3.2</div>
<div class="heatmap-cell bg-error/20 rounded h-full flex items-center justify-center text-on-error-container">-0.2</div>
<div class="heatmap-cell bg-secondary/60 rounded h-full flex items-center justify-center text-on-secondary-container">1.1</div>
<div class="heatmap-cell bg-surface-variant/30 rounded h-full flex items-center justify-center text-on-surface-variant/50">--</div>
<div class="heatmap-cell bg-surface-variant/30 rounded h-full flex items-center justify-center text-on-surface-variant/50">--</div>
<div class="heatmap-cell bg-surface-variant/30 rounded h-full flex items-center justify-center text-on-surface-variant/50">--</div>
<div class="heatmap-cell bg-surface-variant/30 rounded h-full flex items-center justify-center text-on-surface-variant/50">--</div>
<div class="heatmap-cell bg-surface-variant/30 rounded h-full flex items-center justify-center text-on-surface-variant/50">--</div>
<div class="heatmap-cell bg-surface-variant/30 rounded h-full flex items-center justify-center text-on-surface-variant/50">--</div>
<div class="heatmap-cell bg-surface-variant/30 rounded h-full flex items-center justify-center text-on-surface-variant/50">--</div>
</div>
</div>
<!-- Drawdown Curve Chart -->
<div class="col-span-4 bg-surface-container border border-outline-variant rounded p-4 flex flex-col">
<h2 class="text-label-caps font-bold mb-3">DRAWDOWN DEPTH (%)</h2>
<div class="flex-1 relative overflow-hidden bg-surface-container-low/50">
<svg class="w-full h-full" preserveaspectratio="none" viewbox="0 0 400 150">
<path d="M0,0 L50,10 L100,5 L150,45 L200,30 L250,75 L300,40 L350,110 L400,20 L400,0 L0,0 Z" fill="#ffb4ab" fill-opacity="0.2" stroke="#ffb4ab" stroke-width="1.5"></path>
<!-- Grid lines -->
<line stroke="#27272a" stroke-dasharray="2" x1="0" x2="400" y1="50" y2="50"></line>
<line stroke="#27272a" stroke-dasharray="2" x1="0" x2="400" y1="100" y2="100"></line>
</svg>
<div class="absolute bottom-1 right-2 text-[10px] font-data-mono text-error">Current: -2.4%</div>
<div class="absolute top-1 right-2 text-[10px] font-data-mono text-on-surface-variant">Max: -8.24%</div>
</div>
</div>
<!-- Recent Activity Feed -->
<div class="col-span-3 bg-surface-container border border-outline-variant rounded p-4 flex flex-col">
<h2 class="text-label-caps font-bold mb-3 flex items-center justify-between">
                        RECENT ACTIVITY
                        <span class="w-2 h-2 bg-secondary rounded-full animate-pulse"></span>
</h2>
<div class="flex-1 overflow-y-auto custom-scrollbar space-y-2">
<div class="text-[11px] p-2 bg-surface-container-low border-l-2 border-primary flex flex-col gap-1">
<div class="flex justify-between">
<span class="font-bold">Backtest Completed</span>
<span class="opacity-50">14:22</span>
</div>
<p class="text-on-surface-variant line-clamp-1">Strategy-ID: 88493 - Sharper Exit Logic</p>
</div>
<div class="text-[11px] p-2 bg-surface-container-low border-l-2 border-secondary flex flex-col gap-1">
<div class="flex justify-between">
<span class="font-bold text-secondary">Signal Generated</span>
<span class="opacity-50">12:05</span>
</div>
<p class="text-on-surface-variant line-clamp-1">LONG AAPL @ 184.50 (Alloc: 12%)</p>
</div>
<div class="text-[11px] p-2 bg-surface-container-low border-l-2 border-outline flex flex-col gap-1">
<div class="flex justify-between">
<span class="font-bold">Param Update</span>
<span class="opacity-50">09:12</span>
</div>
<p class="text-on-surface-variant line-clamp-1">User-JD adjusted Volatility Threshold</p>
</div>
<div class="text-[11px] p-2 bg-surface-container-low border-l-2 border-primary flex flex-col gap-1">
<div class="flex justify-between">
<span class="font-bold">Report Exported</span>
<span class="opacity-50">Yesterday</span>
</div>
<p class="text-on-surface-variant line-clamp-1">PDF Gen: Q3 Quarterly Alpha Summary</p>
</div>
</div>
</div>
</div>
</div>
</main>
<!-- Micro-interaction script for numbers and charts -->
<script>
        // Simple hover interaction for cards
        document.querySelectorAll('.bg-surface-container-low').forEach(card => {
            card.addEventListener('mouseenter', () => {
                card.classList.add('border-primary/50');
                card.style.transform = 'translateY(-2px)';
                card.style.transition = 'all 0.3s cubic-bezier(0.2, 0.8, 0.2, 1)';
            });
            card.addEventListener('mouseleave', () => {
                card.classList.remove('border-primary/50');
                card.style.transform = 'translateY(0)';
            });
        });

        // Initialize active nav state indicator (already handled in static HTML as per system prompt instructions)
    </script>
</body></html>