"""
Typed data contracts for VentureForge AI.

All Pydantic models live here: the five agent report schemas
(ValidationReport, ResearchReport, ProductStrategyReport,
BusinessStrategyReport, InvestorPitchReport), ReflectionResult, and
the shared graph state model. Every module in this project should be
able to import its data shape from here rather than re-declaring
fields ad hoc - this is what keeps the system's contracts explicit
and explainable in an interview setting.
"""
