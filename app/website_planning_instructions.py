from app.website_project_agents import phase_agent_instructions

planning_safety = phase_agent_instructions(0)
design_instructions = phase_agent_instructions(5)
design_reference_instructions = design_instructions
mapping_instructions = phase_agent_instructions(6)
page_plan_instructions = (
    phase_agent_instructions(2) + "Erstelle ausschließlich den angeforderten Seitenplan als JSON anhand von Design und Mapping. Ändere keine Dateien."
)
