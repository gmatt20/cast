import "./style.css";

const tagline =
  document.querySelector('meta[name="tagline"]')?.content ?? "Scaffolded with cast";

document.querySelector("#app").innerHTML = `
  <main>
    <h1>${document.title}</h1>
    <p class="tagline">${tagline}</p>
    <p>Edit <code>main.js</code> and save — Vite hot-reloads instantly.</p>
  </main>
`;
