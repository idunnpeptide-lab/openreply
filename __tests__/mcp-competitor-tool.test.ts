import { describe, expect, it } from "vitest";
import { MCP_TOOLS, newCompetitorUsername } from "@/lib/mcp/tools";

describe("Trend Watch MCP competitor registration", () => {
  it("advertises an add-competitor write tool to MCP clients", () => {
    const tool = MCP_TOOLS.find((item) => item.name === "replyhalo_add_competitor");
    expect(tool).toBeDefined();
    expect(tool?.securitySchemes).toEqual([
      { type: "oauth2", scopes: ["mcp:trendwatch:write"] },
    ]);
    expect(tool?.inputSchema).toMatchObject({
      required: ["username"],
      properties: {
        username: { type: "string" },
        niche_id: { type: "integer" },
      },
    });
  });

  it.each([
    ["founder.tools", "founder.tools"],
    ["@founder.tools", "founder.tools"],
    ["https://www.instagram.com/founder.tools/", "founder.tools"],
    ["https://instagram.com/founder.tools/?igsh=abc", "founder.tools"],
  ])("normalizes %s to %s", (input, expected) => {
    expect(newCompetitorUsername(input)).toBe(expected);
  });

  it.each([
    "https://not-instagram.com/founder",
    "https://instagram.com/reel/shortcode/",
    "https://instagram.com/explore/",
    "not a username!",
    "",
  ])("rejects invalid competitor input: %s", (input) => {
    expect(() => newCompetitorUsername(input)).toThrow();
  });
});
