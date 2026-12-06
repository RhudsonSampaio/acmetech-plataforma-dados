window.MathJax = {
  loader: { load: [] },
  tex: {
    packages: ["base", "ams", "newcommand", "noundefined"],
    inlineMath: [["\\(", "\\)"]],
  },
  svg: { fontCache: "local" },
  options: { enableMenu: false },
  startup: { typeset: false },
};
