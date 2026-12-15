import {createRequire} from 'node:module';
import {themes as prismThemes} from 'prism-react-renderer';
import type {Config} from '@docusaurus/types';
import type * as Preset from '@docusaurus/preset-classic';

const require = createRequire(import.meta.url);
// Relie les termes de docs/glossaire.md dans toute la doc (generer-glossaire).
const remarkGlossaire = require('./src/remark/glossaire.cjs');

// Placeholders remplacés par scaffold-docs-site.sh : Argos-Domotique eumaios eumaios Documentation du projet — produit, features et décisions
const OWNER = 'Argos-Domotique';
const REPO = 'eumaios';
const TITLE = 'Eumaios';
const TAGLINE = 'Le distributeur de croquettes automatique d’ArgOS';

const config: Config = {
  title: TITLE,
  tagline: TAGLINE,
  url: `https://${OWNER}.github.io`,
  baseUrl: `/${REPO}/`,
  // Un PNG d’abord : certains navigateurs ignorent un favicon SVG.
  favicon: 'img/favicon-eumaios.png',
  headTags: [
    {tagName: 'link', attributes: {rel: 'icon', type: 'image/svg+xml', href: `/${REPO}/img/eumaios.svg`}},
    {tagName: 'link', attributes: {rel: 'apple-touch-icon', href: `/${REPO}/img/apple-touch-icon.png`}},
  ],

  organizationName: OWNER,
  projectName: REPO,

  onBrokenLinks: 'throw',
  markdown: {
    hooks: {
      onBrokenMarkdownLinks: 'throw',
    },
  },

  i18n: {
    defaultLocale: 'fr',
    locales: ['fr'],
  },

  presets: [
    [
      'classic',
      {
        docs: {
          path: '../docs',
          routeBasePath: 'docs',
          sidebarPath: './sidebars.ts',
          numberPrefixParser: false,
          beforeDefaultRemarkPlugins: [remarkGlossaire],
          // Ce que le site publie, rien d’autre : le reste de docs/ (feuille de
          // route, changelog, bugs, ADR, contexte…) sert au dépôt.
          include: ['distributeur/**/*.{md,mdx}', 'glossaire.md'],
        },
        blog: false,
        theme: {
          customCss: './src/css/custom.css',
        },
      } satisfies Preset.Options,
    ],
  ],

  themeConfig: {
    colorMode: {
      defaultMode: 'light',
      disableSwitch: true,
      respectPrefersColorScheme: false,
    },
    navbar: {
      title: TITLE,
      logo: {
        alt: 'Eumaios',
        src: 'img/eumaios.svg',
      },
      items: [
        {
          to: '/',
          label: 'Accueil',
          position: 'left',
        },
        {
          type: 'docSidebar',
          sidebarId: 'distributeurSidebar',
          position: 'left',
          label: 'Le distributeur',
        },
        {
          type: 'doc',
          docId: 'glossaire',
          position: 'left',
          label: 'Glossaire',
        },
        {
          href: `https://github.com/${OWNER}/${REPO}`,
          label: 'GitHub',
          position: 'right',
        },
      ],
    },
    footer: {
      style: 'light',
      copyright: `${TITLE} — documentation.`,
    },
    prism: {
      theme: prismThemes.github,
      darkTheme: prismThemes.dracula,
    },
  } satisfies Preset.ThemeConfig,
};

export default config;
