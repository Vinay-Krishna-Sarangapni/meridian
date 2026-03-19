import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      typography: {
        invert: {
          css: {
            "--tw-prose-body": "rgb(209 213 219)",
            "--tw-prose-headings": "rgb(243 244 246)",
            "--tw-prose-lead": "rgb(156 163 175)",
            "--tw-prose-links": "rgb(96 165 250)",
            "--tw-prose-bold": "rgb(243 244 246)",
            "--tw-prose-counters": "rgb(156 163 175)",
            "--tw-prose-bullets": "rgb(107 114 128)",
            "--tw-prose-hr": "rgb(55 65 81)",
            "--tw-prose-quotes": "rgb(243 244 246)",
            "--tw-prose-quote-borders": "rgb(55 65 81)",
            "--tw-prose-captions": "rgb(156 163 175)",
            "--tw-prose-code": "rgb(243 244 246)",
            "--tw-prose-pre-code": "rgb(209 213 219)",
            "--tw-prose-pre-bg": "rgb(17 24 39)",
            "--tw-prose-th-borders": "rgb(55 65 81)",
            "--tw-prose-td-borders": "rgb(31 41 55)",
          },
        },
      },
    },
  },
  plugins: [],
};

export default config;
