// breeze studio: the only script. Dashboard: a card's video plays (muted) while the mouse is on it.
// Channel page: a scene of the plan jumps the player to it; the scene being played is lit.
document.querySelectorAll(".vthumb video").forEach(video => {
  const card = video.closest(".vcard");
  card.addEventListener("mouseenter", () => { video.play().catch(() => {}); });
  card.addEventListener("mouseleave", () => { video.pause(); });
});
const player = document.getElementById("player");
if (player) {
  const buttons = [...document.querySelectorAll(".seek")];
  buttons.forEach(button => button.addEventListener("click", () => {
    player.currentTime = Number(button.dataset.t) || 0;
    player.play().catch(() => {});
  }));
  player.addEventListener("timeupdate", () => {
    let current = null;
    for (const button of buttons) if (Number(button.dataset.t) <= player.currentTime + 0.05) current = button;
    buttons.forEach(button => button.classList.toggle("now", button === current));
  });
}

// A decision is sent once (2026-12-07: an approved video went to YouTube twice): its form's buttons are disabled at
// the first submit; the server claims the approval anyway (supervision.decide).
document.querySelectorAll("form[data-once]").forEach(form => form.addEventListener("submit", event => {
  if (form.dataset.sent) { event.preventDefault(); return; }
  form.dataset.sent = "1";
  const pressed = event.submitter;
  if (pressed && pressed.name) {                 // a disabled button sends nothing: keep its value in the form
    const kept = document.createElement("input");
    kept.type = "hidden"; kept.name = pressed.name; kept.value = pressed.value; form.append(kept);
  }
  setTimeout(() => form.querySelectorAll("button").forEach(button => { button.disabled = true; }), 0);
}));
