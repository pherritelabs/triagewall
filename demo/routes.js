// Present the console's normal paths through URL fragments. The surrounding
// page can live at any path, including a downloaded file on disk.
function demoWindow(browser) {
  const history = browser.history;
  return {
    get location() {
      const route = browser.location.hash.slice(1);
      const valid = /^\/(overview|behavioral|integrity|triage(?:\/\d+)?)(?:\?.*)?$/.test(route);
      return new URL(valid ? route : "/overview", "https://demo.invalid");
    },
    history: {
      get state() { return history.state; },
      pushState(data, title, path) { history.pushState(data, title, "#" + path); },
      replaceState(data, title, path) { history.replaceState(data, title, "#" + path); },
    },
    addEventListener: browser.addEventListener.bind(browser),
    scrollTo: browser.scrollTo.bind(browser),
  };
}
