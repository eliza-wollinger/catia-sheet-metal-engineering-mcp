"""Run a real MCP session without opening CATIA."""
import asyncio
import json
import os
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    env = {**os.environ, "CATIA_ENABLE_WRITES":"0"}
    params = StdioServerParameters(
        command=sys.executable, args=["-m","catia_sheet_metal_mcp"], env=env
    )
    bend = {"inside_radius_mm": 2.0,"angle_deg": 90.0,"k_factor": 0.4}
    async with stdio_client(params) as (read_stream,write_stream):
        async with ClientSession(read_stream,write_stream) as client:
            await client.initialize()
            tools = await client.list_tools()
            print(f"Connected: {len(tools.tools)} tools discovered.")
            for name, arguments in [
                ("calculate_bend_allowance",{"thickness_mm":1.5,"bend":bend}),
                ("estimate_flat_blank",{"thickness_mm":1.5,"width_mm":50,
                                        "straight_lengths_mm":[40,25],"bends":[bend]}),
                ("estimate_sheet_mass",{"developed_area_mm2":3454.2,
                                         "thickness_mm":1.5,"density_kg_m3":7850}),
            ]:
                result = await client.call_tool(name,arguments=arguments)
                if result.isError:
                    raise RuntimeError(str(result.content))
                print(f"\n{name}:")
                print(json.dumps(result.structuredContent or json.loads(result.content[0].text),
                                 indent=2))

if __name__=="__main__":
    asyncio.run(main())
