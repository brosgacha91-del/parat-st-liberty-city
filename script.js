const starterJobs = [
  { id: "job1", title: "Junior frontend-разработчик", company: "Bright Studio", city: "Алматы", category: "IT", salary: 280000,
    email: "hello@bright.example", description: "Создавать сайты вместе с командой. Подойдёт начинающему специалисту.", date: "Сегодня" },
  { id: "job2", title: "Помощник графического дизайнера", company: "Forma Creative", city: "Астана", category: "Дизайн", salary: 240000,
    email: "team@forma.example", description: "Готовить макеты для соцсетей. Нужно базовое знание Figma.", date: "Вчера" },
  { id: "job3", title: "Младший специалист по маркетингу", company: "Qadam Market", city: "Алматы", category: "Маркетинг", salary: 260000,
    email: "career@qadam.example", description: "Помогать с публикациями и продвижением. Опыт не обязателен.", date: "2 дня назад" },
  { id: "job4", title: "Менеджер по работе с клиентами", company: "Orta Services", city: "Шымкент", category: "Сервис", salary: 220000,
    email: "hr@orta.example", description: "Отвечать на вопросы клиентов. Обучение и удобный график.", date: "3 дня назад" },
  { id: "job5", title: "Стажёр по тестированию сайтов", company: "Pixel Lab", city: "Удалённо", category: "IT", salary: 200000,
    email: "jobs@pixel.example", description: "Проверять сайты и сообщать команде об ошибках. Опыт не нужен.", date: "4 дня назад" },
  { id: "job6", title: "Ассистент отдела продаж", company: "Alma Trade", city: "Алматы", category: "Продажи", salary: 250000,
    email: "work@alma.example", description: "Помогать команде отвечать клиентам и готовить предложения.", date: "5 дней назад" }
];

const starterWorkers = [
  { name: "Данияр Касымов", profession: "Frontend-разработчик", city: "Алматы", experience: "Учебные проекты", skills: "HTML, CSS, JavaScript", email: "daniyar@example.com" },
  { name: "Алия Садыкова", profession: "Графический дизайнер", city: "Астана", experience: "Учебное портфолио", skills: "Figma, Photoshop", email: "aliya@example.com" },
  { name: "Мирас Омаров", profession: "Помощник маркетолога", city: "Алматы", experience: "Стажировка", skills: "Социальные сети, тексты", email: "miras@example.com" },
  { name: "Жанель Ибраева", profession: "Специалист поддержки", city: "Шымкент", experience: "1 год", skills: "Общение, CRM", email: "zhanel@example.com" }
];

const notice = document.querySelector("#notice");
const jobsList = document.querySelector("#jobs-list");
const workersList = document.querySelector("#workers-list");
const applicationsList = document.querySelector("#applications-list");
const profileForm = document.querySelector("#profile-form");
const profileSummary = document.querySelector("#profile-summary");
const modal = document.querySelector("#job-modal");

function showNotice(message, isError) {
  notice.textContent = message;
  notice.classList.add("is-visible");
  notice.classList.toggle("is-error", isError);
}

function loadData(key, defaultValue) {
  try {
    const saved = localStorage.getItem(key);
    return saved ? JSON.parse(saved) : defaultValue;
  } catch (error) {
    console.error("Не удалось загрузить данные:", error);
    showNotice("Не удалось загрузить сохранённые данные.", true);
    return defaultValue;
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
  return String(text).replace(/[&<>"']/g, function (symbol) {
    return symbols[symbol];
  });
}

function formatSalary(amount) {
  return Number(amount).toLocaleString("ru-RU") + " ₸ / месяц";
}

let jobs = loadData("find-a-job-jobs", starterJobs);
let applications = loadData("find-a-job-applications", []);
let profile = loadData("find-a-job-profile", null);
let selectedJobId = "";

function renderJobs() {
  const search = document.querySelector("#job-search").value.toLowerCase();
  const city = document.querySelector("#city-filter").value;
  const category = document.querySelector("#category-filter").value;
  const visibleJobs = jobs.filter(function (job) {
    const text = (job.title + " " + job.company + " " + job.city + " " + job.description).toLowerCase();
    return text.includes(search) && (!city || job.city === city) && (!category || job.category === category);
  });

  jobsList.innerHTML = visibleJobs.map(function (job) {
    return `<article class="job-card">
      <div class="card-top"><span class="tag">${escapeHtml(job.category)}</span><span class="card-date">${escapeHtml(job.date)}</span></div>
      <h3>${escapeHtml(job.title)}</h3><p class="card-company">${escapeHtml(job.company)}</p>
      <p class="card-meta">${escapeHtml(job.city)} · ${escapeHtml(job.category)}</p>
      <p class="card-description">${escapeHtml(job.description)}</p>
      <div class="card-bottom"><span class="salary">${formatSalary(job.salary)}</span>
      <button class="small-button" type="button" data-job-id="${escapeHtml(job.id)}">Подробнее</button></div>
    </article>`;
  }).join("");

  document.querySelector("#jobs-count").textContent = "Найдено: " + visibleJobs.length;
  document.querySelector("#jobs-empty").hidden = visibleJobs.length > 0;
}

function renderWorkers() {
  const search = document.querySelector("#worker-search").value.toLowerCase();
  const workers = profile ? [profile].concat(starterWorkers) : starterWorkers;
  const visibleWorkers = workers.filter(function (worker) {
    const text = worker.name + " " + worker.profession + " " + worker.city + " " + worker.skills;
    return text.toLowerCase().includes(search);
  });

  workersList.innerHTML = visibleWorkers.map(function (worker) {
    return `<article class="worker-card">
      <div class="card-top"><span class="tag">${escapeHtml(worker.city)}</span></div>
      <h3>${escapeHtml(worker.name)}</h3><p class="card-company">${escapeHtml(worker.profession)}</p>
      <p class="card-meta">Опыт: ${escapeHtml(worker.experience || "не указан")}</p>
      <p class="card-description"><strong>Навыки:</strong> ${escapeHtml(worker.skills)}</p>
      <a class="text-link" href="mailto:${escapeHtml(worker.email)}">Написать кандидату</a>
    </article>`;
  }).join("");
  document.querySelector("#workers-empty").hidden = visibleWorkers.length > 0;
}

function renderApplications() {
  let html = "";
  let count = 0;
  applications.forEach(function (application) {
    const job = jobs.find(function (item) {
      return item.id === application.jobId;
    });
    if (job) {
      html += `<article class="application-card">
        <div class="card-top"><span class="tag">Отклик отправлен</span></div>
        <h3>${escapeHtml(job.title)}</h3><p class="card-company">${escapeHtml(job.company)} · ${escapeHtml(job.city)}</p>
        <p class="card-meta">Дата: ${escapeHtml(application.date)}</p><span class="salary">${formatSalary(job.salary)}</span>
      </article>`;
      count += 1;
    }
  });
  applicationsList.innerHTML = html;
  document.querySelector("#applications-empty").hidden = count > 0;
  document.querySelector("#application-count").textContent = count;
}

function renderProfile() {
  if (!profile) {
    profileSummary.hidden = true;
    return;
  }

  profileForm.elements.name.value = profile.name;
  profileForm.elements.profession.value = profile.profession;
  profileForm.elements.city.value = profile.city;
  profileForm.elements.email.value = profile.email;
  profileForm.elements.experience.value = profile.experience;
  profileForm.elements.skills.value = profile.skills;
  profileForm.elements.about.value = profile.about;
  profileSummary.innerHTML = "<strong>Резюме сохранено</strong><p>" +
    escapeHtml(profile.name) + " — " + escapeHtml(profile.profession) + ", " + escapeHtml(profile.city) + ".</p>";
  profileSummary.hidden = false;
}

function showView(name) {
  document.querySelectorAll(".page-section").forEach(function (section) {
    section.hidden = section.id !== "view-" + name;
  });
  document.querySelectorAll(".nav-link").forEach(function (button) {
    button.classList.toggle("is-active", button.dataset.view === name);
  });
  document.querySelector("#view-" + name).scrollIntoView({ behavior: "smooth" });
}

function openJob(id) {
  const job = jobs.find(function (item) {
    return item.id === id;
  });
  if (!job) {
    showNotice("Вакансия не найдена.", true);
    return;
  }

  selectedJobId = job.id;
  document.querySelector("#modal-company").textContent = job.company;
  document.querySelector("#modal-title").textContent = job.title;
  document.querySelector("#modal-meta").textContent = job.city + " · " + job.category + " · " + formatSalary(job.salary);
  document.querySelector("#modal-description").textContent = job.description;
  document.querySelector("#modal-email").href = "mailto:" + job.email;
  const alreadyApplied = applications.some(function (item) {
    return item.jobId === job.id;
  });
  const applyButton = document.querySelector("#apply-button");
  applyButton.disabled = alreadyApplied;
  applyButton.textContent = alreadyApplied ? "Вы уже откликнулись" : "Откликнуться";
  modal.hidden = false;
}

document.querySelectorAll("[data-view]").forEach(function (button) {
  button.addEventListener("click", function () {
    showView(button.dataset.view);
  });
});
document.querySelector("#job-search").addEventListener("input", renderJobs);
document.querySelector("#city-filter").addEventListener("change", renderJobs);
document.querySelector("#category-filter").addEventListener("change", renderJobs);
document.querySelector("#worker-search").addEventListener("input", renderWorkers);

jobsList.addEventListener("click", function (event) {
  const button = event.target.closest("[data-job-id]");
  if (button) openJob(button.dataset.jobId);
});
document.querySelector("#modal-close").addEventListener("click", function () {
  modal.hidden = true;
});
modal.addEventListener("click", function (event) {
  if (event.target === modal) modal.hidden = true;
});
document.addEventListener("keydown", function (event) {
  if (event.key === "Escape") modal.hidden = true;
});

document.querySelector("#apply-button").addEventListener("click", function () {
  if (!profile) {
    modal.hidden = true;
    showNotice("Сначала заполни резюме, чтобы откликнуться.", false);
    showView("profile");
    return;
  }

  const newApplications = applications.concat({
    jobId: selectedJobId,
    date: new Date().toLocaleDateString("ru-RU")
  });
  if (saveData("find-a-job-applications", newApplications)) {
    applications = newApplications;
    renderApplications();
    modal.hidden = true;
    showNotice("Отклик сохранён. Его можно посмотреть в разделе «Мои отклики».", false);
  }
});

profileForm.addEventListener("submit", function (event) {
  event.preventDefault();
  if (!profileForm.reportValidity()) return;

  const newProfile = {
    name: profileForm.elements.name.value.trim(),
    profession: profileForm.elements.profession.value.trim(),
    city: profileForm.elements.city.value.trim(),
    email: profileForm.elements.email.value.trim(),
    experience: profileForm.elements.experience.value.trim(),
    skills: profileForm.elements.skills.value.trim(),
    about: profileForm.elements.about.value.trim()
  };
  if (!newProfile.name || !newProfile.profession || !newProfile.city || !newProfile.email ||
      !newProfile.skills || !newProfile.about) {
    showNotice("Заполни все обязательные поля резюме.", true);
    return;
  }
  if (saveData("find-a-job-profile", newProfile)) {
    profile = newProfile;
    renderProfile();
    renderWorkers();
    showNotice("Резюме сохранено и добавлено в каталог кандидатов.", false);
  }
});

document.querySelector("#job-form").addEventListener("submit", function (event) {
  event.preventDefault();
  const form = event.currentTarget;
  if (!form.reportValidity()) return;

  const newJob = {
    id: "job-" + Date.now(),
    title: form.elements.title.value.trim(),
    company: form.elements.company.value.trim(),
    city: form.elements.city.value.trim(),
    category: form.elements.category.value,
    salary: Number(form.elements.salary.value),
    email: form.elements.email.value.trim(),
    description: form.elements.description.value.trim(),
    date: "Только что"
  };
  if (!newJob.title || !newJob.company || !newJob.city || !newJob.salary ||
      !newJob.email || !newJob.description) {
    showNotice("Проверь поля вакансии и укажи зарплату.", true);
    return;
  }

  const newJobs = [newJob].concat(jobs);
  if (saveData("find-a-job-jobs", newJobs)) {
    jobs = newJobs;
    form.reset();
    renderJobs();
    showNotice("Вакансия опубликована и появилась в списке.", false);
    showView("jobs");
  }
});

renderJobs();
renderWorkers();
renderApplications();
renderProfile();
