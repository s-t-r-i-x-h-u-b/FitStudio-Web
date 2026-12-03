document.addEventListener("DOMContentLoaded", () => {
  document.addEventListener("submit", (event) => {
    const form = event.target;
    if (form.matches(".js-cancel-booking-form")) {
      const deadlineHours = form.dataset.deadlineHours || "6";
      const confirmed = window.confirm(
        `Подтвердите отмену записи. При отмене менее чем за ${deadlineHours} ч. до начала с абонемента списывается 1 занятие.`
      );
      if (!confirmed) {
        event.preventDefault();
        return;
      }
    }

    const submitBtn = form.querySelector('button[type="submit"]');
    if (submitBtn && !submitBtn.disabled) {
      submitBtn.disabled = true;
      submitBtn.dataset.originalText = submitBtn.innerText;
      submitBtn.innerText = "Выполняется...";
    }
  });
});
