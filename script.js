const starterJobs = [
  { id: "job1", title: "Junior frontend-разработчик", company: "Bright Studio", city: "Алматы", category: "IT", salary: 280000, email: "hello@bright.example", description: "Создавать сайты вместе с командой. Подойдёт начинающему специалисту.", date: "Сегодня" },
  { id: "job2", title: "Помощник графического дизайнера", company: "Forma Creative", city: "Астана", category: "Дизайн", salary: 240000, email: "team@forma.example", description: "Готовить макеты для соцсетей. Нужно базовое знание Figma.", date: "Вчера" },
  { id: "job3", title: "Младший специалист по маркетингу", company: "Qadam Market", city: "Алматы", category: "Маркетинг", salary: 260000, email: "career@qadam.example", description: "Помогать с публикациями и продвижением. Опыт не обязателен.", date: "2 дня назад" },
  { id: "job4", title: "Менеджер по работе с клиентами", company: "Orta Services", city: "Шымкент", category: "Сервис", salary: 220000, email: "hr@orta.example", description: "Отвечать на вопросы клиентов. Обучение и удобный график.", date: "3 дня назад" },
  { id: "job5", title: "Стажёр по тестированию сайтов", company: "Pixel Lab", city: "Удалённо", category: "IT", salary: 200000, email: "jobs@pixel.example", description: "Проверять сайты и сообщать команде об ошибках. Опыт не нужен.", date: "4 дня назад" },
  { id: "job6", title: "Ассистент отдела продаж", company: "Alma Trade", city: "Алматы", category: "Продажи", salary: 250000, email: "work@alma.example", description: "Помогать команде отвечать клиентам и готовить предложения.", date: "5 дней назад" }
];

const starterWorkers = [
  { name: "Данияр Касымов", profession: "Frontend-разработчик", city: "Алматы", experience: "Учебные проекты", skills: "HTML, CSS, JavaScript", email: "daniyar@example.com" },
  { name: "Алия Садыкова", profession: "Графический дизайнер", city: "Астана", experience: "Учебное портфолио", skills: "Figma, Photoshop", email: "aliya@example.com" },
  { name: "Мирас Омаров", profession: "Помощник маркетолога", city: "Алматы", experience: "Стажировка", skills: "Социальные сети, тексты", email: "miras@example.com" },
  { name: "Жанель Ибраева", profession: "Специалист поддержки", city: "Шымкент", experience: "1 год", skills: "Общение, CRM", email: "zhanel@example.com" }
];

const $ = (selector) => document.querySelector(selector);
const on = (selector, event, handler) => $(selector).addEventListener(event, handler);
const notice = $("#notice");
const jobsList = $("#jobs-list");
const workersList = $("#workers-list");
const applicationsList = $("#applications-list");
const profileForm = $("#profile-form");
const profileSummary = $("#profile-summary");
const modal = $("#job-modal");

function showNotice(message, isError = false) {
  notice.textContent = message;
  notice.classList.add("is-visible");
  notice.classList.toggle("is-error", isError);
}

function loadData(key, fallback) {
  try {
    const saved = localStorage.getItem(key);
    return saved ? JSON.parse(saved) : fallback;
  } catch (error) {
    console.error("Не удалось загрузить данные:", error);
    showNotice("Не удалось загрузить сохранённые данные.", true);
    return fallback;
  }
}

function saveData(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
    return true;
  } catch (error) {
    console.error("Не удалось сохранить данные:", error);
    showNotice("Не удалось сохранить данные. Попробуй ещё раз.", true);
    return false;
  }
}

function escapeHtml(text) {
  const symbols = { "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;" };
  return String(text).replace(/[&<>"']/g, (symbol) => symbols[symbol]);
}

function formatSalary(amount) {
  return Number(amount).toLocaleString("ru-RU") + " ₸ / месяц";
}

let jobs = loadData("find-a-job-jobs", starterJobs);
let applications = loadData("find-a-job-applications", []);
let profile = loadData("find-a-job-profile", null);
let selectedJobId = "";

function renderJobs() {
  const search = $("#job-search").value.toLowerCase();
  const city = $("#city-filter").value;
  const category = $("#category-filter").value;
  const visible = jobs.filter((job) => {
    const text = `${job.title} ${job.company} ${job.city} ${job.description}`.toLowerCase();
    return text.includes(search) && (!city || job.city === city) && (!category || job.category === category);
  });

  jobsList.innerHTML = visible.map((job) => `
    <article class="job-card"><div class="card-top"><span class="tag">${escapeHtml(job.category)}</span><span class="card-date">${escapeHtml(job.date)}</span></div>
      <h3>${escapeHtml(job.title)}</h3><p class="card-company">${escapeHtml(job.company)}</p>
      <p class="card-meta">${escapeHtml(job.city)} · ${escapeHtml(job.category)}</p><p class="card-description">${escapeHtml(job.description)}</p>
      <div class="card-bottom"><span class="salary">${formatSalary(job.salary)}</span><button class="small-button" type="button" data-job-id="${escapeHtml(job.id)}">Подробнее</button></div>
    </article>`).join("");

  $("#jobs-count").textContent = "Найдено: " + visible.length;
  $("#jobs-empty").hidden = visible.length > 0;
}

function renderWorkers() {
  const search = $("#worker-search").value.toLowerCase();
  const workers = profile ? [profile].concat(starterWorkers) : starterWorkers;
  const visible = workers.filter((worker) => {
    const text = `${worker.name} ${worker.profession} ${worker.city} ${worker.skills}`;
    return text.toLowerCase().includes(search);
  });

  workersList.innerHTML = visible.map((worker) => `
    <article class="worker-card"><div class="card-top"><span class="tag">${escapeHtml(worker.city)}</span></div>
      <h3>${escapeHtml(worker.name)}</h3><p class="card-company">${escapeHtml(worker.profession)}</p>
      <p class="card-meta">Опыт: ${escapeHtml(worker.experience || "не указан")}</p><p class="card-description"><strong>Навыки:</strong> ${escapeHtml(worker.skills)}</p>
      <a class="text-link" href="mailto:${escapeHtml(worker.email)}">Написать кандидату</a>
    </article>`).join("");
  $("#workers-empty").hidden = visible.length > 0;
}

function renderApplications() {
  let count = 0;
  applicationsList.innerHTML = applications.map((application) => {
    const job = jobs.find((item) => item.id === application.jobId);
    if (!job) return "";
    count += 1;
    return `<article class="application-card"><div class="card-top"><span class="tag">Отклик отправлен</span></div>
      <h3>${escapeHtml(job.title)}</h3><p class="card-company">${escapeHtml(job.company)} · ${escapeHtml(job.city)}</p>
      <p class="card-meta">Дата: ${escapeHtml(application.date)}</p><span class="salary">${formatSalary(job.salary)}</span></article>`;
  }).join("");
  $("#applications-empty").hidden = count > 0;
  $("#application-count").textContent = count;
}

function renderProfile() {
  if (!profile) {
    profileSummary.hidden = true;
    return;
  }
  Object.keys(profile).forEach((key) => profileForm.elements[key].value = profile[key]);
  profileSummary.innerHTML = `<strong>Резюме сохранено</strong><p>${escapeHtml(profile.name)} — ${escapeHtml(profile.profession)}, ${escapeHtml(profile.city)}.</p>`;
  profileSummary.hidden = false;
}

function showView(name) {
  document.querySelectorAll(".page-section").forEach((section) => {
    section.hidden = section.id !== "view-" + name;
  });
  document.querySelectorAll(".nav-link").forEach((button) => {
    button.classList.toggle("is-active", button.dataset.view === name);
  });
  $("#view-" + name).scrollIntoView({ behavior: "smooth" });
}

function openJob(id) {
  const job = jobs.find((item) => item.id === id);
  if (!job) {
    showNotice("Вакансия не найдена.", true);
    return;
  }
  selectedJobId = job.id;
  $("#modal-company").textContent = job.company;
  $("#modal-title").textContent = job.title;
  $("#modal-meta").textContent = `${job.city} · ${job.category} · ${formatSalary(job.salary)}`;
  $("#modal-description").textContent = job.description;
  $("#modal-email").href = "mailto:" + job.email;
  const applied = applications.some((item) => item.jobId === job.id);
  $("#apply-button").disabled = applied;
  $("#apply-button").textContent = applied ? "Вы уже откликнулись" : "Откликнуться";
  modal.hidden = false;
}

document.querySelectorAll("[data-view]").forEach((button) => {
  button.addEventListener("click", () => showView(button.dataset.view));
});
on("#job-search", "input", renderJobs);
on("#city-filter", "change", renderJobs);
on("#category-filter", "change", renderJobs);
on("#worker-search", "input", renderWorkers);

jobsList.addEventListener("click", (event) => {
  const button = event.target.closest("[data-job-id]");
  if (button) openJob(button.dataset.jobId);
});
on("#modal-close", "click", () => modal.hidden = true);
modal.addEventListener("click", (event) => {
  if (event.target === modal) modal.hidden = true;
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") modal.hidden = true;
});

on("#apply-button", "click", () => {
  if (!profile) {
    modal.hidden = true;
    showNotice("Сначала заполни резюме, чтобы откликнуться.");
    showView("profile");
    return;
  }
  const next = applications.concat({
    jobId: selectedJobId,
    date: new Date().toLocaleDateString("ru-RU")
  });
  if (saveData("find-a-job-applications", next)) {
    applications = next;
    renderApplications();
    modal.hidden = true;
    showNotice("Отклик сохранён. Его можно посмотреть в разделе «Мои отклики».");
  }
});

profileForm.addEventListener("submit", (event) => {
  event.preventDefault();
  if (!profileForm.reportValidity()) return;
  const newProfile = Object.fromEntries(new FormData(profileForm));
  Object.keys(newProfile).forEach((key) => newProfile[key] = newProfile[key].trim());
  if (["name", "profession", "city", "email", "skills", "about"].some((key) => !newProfile[key])) {
    showNotice("Заполни все обязательные поля резюме.", true);
    return;
  }
  if (saveData("find-a-job-profile", newProfile)) {
    profile = newProfile;
    renderProfile();
    renderWorkers();
    showNotice("Резюме сохранено и добавлено в каталог кандидатов.");
  }
});

on("#job-form", "submit", (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  if (!form.reportValidity()) return;
  const newJob = Object.fromEntries(new FormData(form));
  Object.keys(newJob).forEach((key) => newJob[key] = newJob[key].trim());
  newJob.id = "job-" + Date.now();
  newJob.salary = Number(newJob.salary);
  newJob.date = "Только что";
  if (["title", "company", "city", "salary", "email", "description"].some((key) => !newJob[key])) {
    showNotice("Проверь поля вакансии и укажи зарплату.", true);
    return;
  }
  const next = [newJob].concat(jobs);
  if (saveData("find-a-job-jobs", next)) {
    jobs = next;
    form.reset();
    renderJobs();
    showNotice("Вакансия опубликована и появилась в списке.");
    showView("jobs");
  }
});

renderJobs();
renderWorkers();
renderApplications();
renderProfile();
