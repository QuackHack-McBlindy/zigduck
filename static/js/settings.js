const pages = {
  automations: "Automations",
  rooms: "Rooms",
  devices: "Devices",
  scenes: "Scenes",
  tv: "TV",
  "tv-guide": "TV-Guide",
  secrets: "Secrets",
  github: "GitHub"
};

const app = document.getElementById("app");

function render() {
  const key = location.hash.slice(1);

  if (pages[key]) {
    app.innerHTML = `
      <a class="back" href="#">← Settings</a>
      <h1>${pages[key]}</h1>
      <div class="placeholder">${pages[key]} settings</div>`;
  } else {
    app.innerHTML = `
      <h1>Settings</h1>
      <nav>
        ${Object.entries(pages).map(([id, name]) => `
          <a class="card" href="#${id}">
            ${name}
            <span class="arrow">→</span>
          </a>
        `).join("")}
      </nav>`;
  }
}

window.addEventListener("hashchange", render);
render();
