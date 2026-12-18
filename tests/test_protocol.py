import json
import os
import sys
import unittest
from math import pi
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

class ProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        env={**os.environ,"CATIA_ENABLE_WRITES":"0"}
        params=StdioServerParameters(command=sys.executable,args=["-m","catia_sheet_metal_mcp"],env=env)
        async with stdio_client(params) as (read,write):
            async with ClientSession(read,write) as s:
                await s.initialize()
                tools=await s.list_tools()
                self.assertEqual(len(tools.tools),27)
                by_name={t.name:t for t in tools.tools}
                self.assertTrue(by_name["calculate_bend_allowance"].annotations.readOnlyHint)
                self.assertFalse(by_name["create_flat_plate"].annotations.readOnlyHint)
                r=await s.call_tool("calculate_bend_allowance",{
                    "thickness_mm":1.5,"bend":{"inside_radius_mm":2,"angle_deg":90,"k_factor":.4}})
                self.assertFalse(r.isError)
                data=r.structuredContent or json.loads(r.content[0].text)
                self.assertAlmostEqual(data["bend_allowance_mm"],pi/2*2.6)
                r=await s.call_tool("generate_flat_blank_dxf",{
                    "length_mm":100,"width_mm":50,
                    "holes":[{"x_mm":10,"y_mm":10,"diameter_mm":6}],
                    "bend_lines":[{"x_mm":40,"clearance_mm":3}]})
                self.assertFalse(r.isError)
                data=r.structuredContent or json.loads(r.content[0].text)
                self.assertIn("0\nCIRCLE\n",data["dxf_text"])
                self.assertTrue(data["dxf_text"].endswith("0\nEOF\n"))
                invalid=await s.call_tool("calculate_bend_allowance",{
                    "thickness_mm":0,"bend":{"inside_radius_mm":2,"angle_deg":90,"k_factor":.4}})
                self.assertTrue(invalid.isError)
                denied=await s.call_tool("create_part",{"confirm":True})
                self.assertTrue(denied.isError)
                self.assertIn("CAD writes disabled",str(denied.content))

if __name__ == "__main__": unittest.main()
