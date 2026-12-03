document.addEventListener("DOMContentLoaded", () => {
  const filterForm = document.getElementById("schedule-filter-form");
  const gridContainer = document.getElementById("session-grid");
  if (!filterForm || !gridContainer) return;

  const updateSchedule = async () => {
    const params = new URLSearchParams(new FormData(filterForm));
    const url = `${filterForm.action}?${params.toString()}`;
    try {
      gridContainer.style.opacity = "0.5";
      const response = await fetch(url, {
        headers: { "X-Requested-With": "XMLHttpRequest" },
      });
      if (response.ok) {
        gridContainer.innerHTML = await response.text();
        window.history.replaceState({}, "", url);
      }
    } catch (err) {
      console.error("Ошибка загрузки расписания:", err);
    } finally {
      gridContainer.style.opacity = "1";
    }
  };

  filterForm.querySelectorAll("input, select").forEach((el) => {
    el.addEventListener("change", updateSchedule);
  });
});
