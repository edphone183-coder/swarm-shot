"""MES One dashboard generator (simulation only — static, offline HTML report).

The dashboard is a *reader* of ``reports/dashboard_data.json``; it never computes
performance figures of its own and renders any missing value as "unavailable".

Use ``from mesone.dashboard.build import build_dashboard``.
"""
