"""
Streamlit presentation layer for VentureForge AI.

Three pages only: Startup Idea (input), Agent Monitor (live
execution/reflection/routing visibility), and Final Report (download
as Markdown). Per Rule 10, this package renders state - it does not
decide what happens next. All orchestration decisions are read from
the workflow/ package's state output, never computed here.
"""
