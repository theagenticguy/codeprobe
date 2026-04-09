import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";
import sitemap from "@astrojs/sitemap";
import mermaid from "astro-mermaid";
import starlightPageActions from "starlight-page-actions";
import starlightLlmsTxt from "starlight-llms-txt";

export default defineConfig({
  site: "https://theagenticguy.github.io",
  base: "/codeprobe",

  integrations: [
    mermaid(),
    starlight({
      title: "codeprobe",
      description:
        "Config-driven multi-language static analysis with SARIF output for CI/CD and AI coding assistants",

      favicon: "/favicon.svg",

      social: [
        {
          icon: "github",
          label: "GitHub",
          href: "https://github.com/theagenticguy/codeprobe",
        },
      ],

      editLink: {
        baseUrl:
          "https://github.com/theagenticguy/codeprobe/edit/main/docs/",
      },

      lastUpdated: true,

      tableOfContents: {
        minHeadingLevel: 2,
        maxHeadingLevel: 4,
      },

      customCss: ["./src/styles/custom.css"],

      sidebar: [
        { label: "Home", slug: "index" },
        {
          label: "Getting Started",
          autogenerate: { directory: "getting-started" },
        },
        {
          label: "User Guide",
          autogenerate: { directory: "user-guide" },
        },
        {
          label: "Reference",
          collapsed: true,
          autogenerate: { directory: "reference" },
        },
      ],

      plugins: [
        starlightPageActions({
          actions: {
            chatgpt: true,
            claude: true,
            markdown: true,
          },
        }),
        starlightLlmsTxt({
          projectName: "codeprobe",
          description:
            "Config-driven multi-language static analysis CLI with SARIF output, auto-detection, and CI/CD integration for AI coding assistants.",
          promote: ["index*", "getting-started/*"],
          exclude: [],
        }),
      ],
    }),
    sitemap(),
  ],

  markdown: {
    remarkPlugins: [remarkStripMdLinks],
  },
});

/**
 * Remark plugin: rewrites relative .md/.mdx links to trailing-slash URLs.
 * Keeps raw markdown links working on GitHub while producing correct URLs
 * for the built Starlight site.
 */
function remarkStripMdLinks() {
  return (tree) => {
    visitLinks(tree);
  };
}

function visitLinks(node) {
  if (node.type === "link" && node.url) {
    // Only process relative links (not http://, mailto:, etc.)
    if (!/^[a-z]+:/i.test(node.url)) {
      const [path, fragment] = node.url.split("#");
      if (path.endsWith(".md") || path.endsWith(".mdx")) {
        const stripped = path.replace(/\.mdx?$/, "/");
        node.url = fragment ? `${stripped}#${fragment}` : stripped;
      }
    }
  }
  if (node.children) {
    for (const child of node.children) {
      visitLinks(child);
    }
  }
}
