const notice = document.querySelector("#notice");
const jobsList = document.querySelector("#jobs-list");
const favoritesList = document.querySelector("#favorites-list");
const workersList = document.querySelector("#workers-list");
const applicationsList = document.querySelector("#applications-list");
const interviewsList = document.querySelector("#interviews-list");
const interviewCount = document.querySelector("#interview-count");
const blacklistList = document.querySelector("#blacklist-list");
const blacklistForm = document.querySelector("#blacklist-form");
const employmentType = document.querySelector("#employment-type");
const contractFields = document.querySelector("#contract-fields");
const profileForm = document.querySelector("#profile-form");
const profileSummary = document.querySelector("#profile-summary");
const modal = document.querySelector("#job-modal");
const interviewModal = document.querySelector("#interview-modal");
const interviewForm = document.querySelector("#interview-form");
const interviewMode = document.querySelector("#interview-mode");
const authScreen = document.querySelector("#auth-screen");
const authNotice = document.querySelector("#auth-notice");
const appShell = document.querySelector("#app-shell");
const loginForm = document.querySelector("#login-form");
const registerForm = document.querySelector("#register-form");
const registerRole = document.querySelector("#register-role");
const companyField = document.querySelector("#company-field");

function showNotice(message, isError) {
  const target = appShell.hidden ? authNotice : notice;
  target.textContent = message;
  target.classList.add("is-visible");
  target.classList.toggle("is-error", isError);
}

async function apiRequest(path, options) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("Сервер недоступен. Запусти проект через VS Code или npm run dev.");
  }

  let payload;
  try {
    payload = await response.json();
  } catch {
    throw new Error("Сервер вернул некорректный ответ.");
  }
  if (!response.ok) {
    throw new Error(payload.error || "Не удалось выполнить запрос.");
  }
  return payload;
}

function jsonRequest(method, value) {
  return {
    method: method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(value)
  };
}

function showApiError(error) {
  console.error("Ошибка работы с сервером:", error);
  showNotice(error.message || "Не удалось выполнить запрос к серверу.", true);
}

async function migrateLocalData(role) {
  const keys = {
    jobs: "find-a-job-jobs",
    applications: "find-a-job-applications",
    favorites: "find-a-job-favorites",
    profile: "find-a-job-profile"
  };
  let hasLegacyData = false;
  const payload = { jobs: [], applications: [], favorites: [], profile: null };
  const allowedKeys = role === "employer" ? ["jobs"] : Object.keys(keys);

  try {
    allowedKeys.forEach(function (name) {
      const saved = localStorage.getItem(keys[name]);
      if (saved !== null) {
        hasLegacyData = true;
        payload[name] = JSON.parse(saved);
      }
    });
    if (!hasLegacyData) return;

    const result = await apiRequest("/api/migrate", jsonRequest("POST", payload));
    result.migratedKeys.forEach(function (name) {
      localStorage.removeItem(keys[name]);
    });
  } catch (error) {
    console.error("Не удалось перенести старые данные в SQLite:", error);
    showNotice("Не удалось перенести часть старых данных. Попробуй позже.", true);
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

function formatInterviewTime(value) {
  return new Date(value).toLocaleString("ru-RU", {
    dateStyle: "long",
    timeStyle: "short"
  });
}

let jobs = [];
let workers = [];
let jobApplicants = [];
let interviews = [];
let applications = [];
let favoriteJobIds = [];
let blacklistEntries = [];
let profile = null;
let currentUser = null;
let selectedJobId = "";
let selectedInterviewApplicant = null;

function renderJobCard(job) {
  const isFavorite = favoriteJobIds.includes(job.id);
  const favoriteButton = currentUser.role === "seeker"
    ? `<button class="small-button${isFavorite ? " is-favorite" : ""}" type="button" data-favorite-id="${escapeHtml(job.id)}" aria-pressed="${isFavorite}">
        ${isFavorite ? "Убрать из избранного" : "В избранное"}
      </button>`
    : "";
  const ownerLabel = currentUser.role === "employer" && job.isMine
    ? '<span class="tag">Моя вакансия</span>'
    : "";
  const employmentLabel = job.employmentType === "contract"
    ? `Контракт · ${escapeHtml(job.contractDurationMonths)} мес.`
    : "Полная занятость";
  return `<article class="job-card">
    <div class="card-top"><span class="tag">${escapeHtml(job.category)}</span><span class="card-date">${escapeHtml(job.date)}</span></div>
    <h3>${escapeHtml(job.title)}</h3><p class="card-company">${escapeHtml(job.company)}</p>
    <p class="card-meta">${escapeHtml(job.city)} · ${escapeHtml(job.category)}</p>
    <p class="card-meta"><strong>${employmentLabel}</strong></p>
    <p class="card-description">${escapeHtml(job.description)}</p>
    <div class="card-bottom"><span class="salary">${formatSalary(job.salary)}</span>
    <div class="job-actions">${ownerLabel}${favoriteButton}
      <button class="small-button" type="button" data-job-id="${escapeHtml(job.id)}">Подробнее</button>
    </div></div>
  </article>`;
}

function renderJobs() {
  const search = document.querySelector("#job-search").value.toLowerCase();
  const city = document.querySelector("#city-filter").value;
  const category = document.querySelector("#category-filter").value;
  const visibleJobs = jobs.filter(function (job) {
    const text = (job.title + " " + job.company + " " + job.city + " " + job.description).toLowerCase();
    return text.includes(search) && (!city || job.city === city) && (!category || job.category === category);
  });

  jobsList.innerHTML = visibleJobs.map(renderJobCard).join("");

  document.querySelector("#jobs-count").textContent = "Найдено: " + visibleJobs.length;
  document.querySelector("#jobs-empty").hidden = visibleJobs.length > 0;
}

function renderFavorites() {
  const favoriteJobs = jobs.filter(function (job) {
    return favoriteJobIds.includes(job.id);
  });
  favoritesList.innerHTML = favoriteJobs.map(renderJobCard).join("");
  document.querySelector("#favorites-empty").hidden = favoriteJobs.length > 0;
  document.querySelector("#favorite-count").textContent = favoriteJobs.length;
}

async function toggleFavorite(id) {
  const wasFavorite = favoriteJobIds.includes(id);
  try {
    const response = wasFavorite
      ? await apiRequest("/api/favorites/" + encodeURIComponent(id), { method: "DELETE" })
      : await apiRequest("/api/favorites", jsonRequest("POST", { jobId: id }));
    favoriteJobIds = response.favorites;
    renderJobs();
    renderFavorites();
    showNotice(wasFavorite ? "Вакансия удалена из избранного." : "Вакансия добавлена в избранное.", false);
  } catch (error) {
    showApiError(error);
  }
}

function renderWorkers() {
  const search = document.querySelector("#worker-search").value.toLowerCase();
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
      <a class="text-link" href="mailto:${escapeHtml(worker.email)}">Написать по email</a>
    </article>`;
  }).join("");
  document.querySelector("#workers-empty").hidden = visibleWorkers.length > 0;
}

function renderBlacklist() {
  blacklistList.innerHTML = blacklistEntries.map(function (entry) {
    const typeLabel = entry.targetType === "company" ? "Компания" : "Работник";
    const deleteButton = currentUser.role === "admin"
      ? `<button class="small-button" type="button" data-blacklist-delete="${escapeHtml(entry.id)}">Снять блокировку</button>`
      : "";
    return `<article class="application-card">
      <div class="card-top"><span class="tag">${typeLabel}</span></div>
      <h3>${escapeHtml(entry.targetName)}</h3>
      <p class="card-description">${escapeHtml(entry.reason)}</p>
      <div class="card-bottom"><span class="card-date">Добавлено: ${escapeHtml(entry.createdAt)}</span>${deleteButton}</div>
    </article>`;
  }).join("");
  document.querySelector("#blacklist-empty").hidden = blacklistEntries.length > 0;
}

function updateContractFields() {
  const isContract = employmentType.value === "contract";
  contractFields.hidden = !isContract;
  document.querySelector("#job-form").elements.contractDurationMonths.required = isContract;
  document.querySelector("#job-form").elements.employerTerms.required = isContract;
  document.querySelector("#job-form").elements.workerTerms.required = isContract;
}

function updateInterviewModeFields() {
  const isOnline = interviewMode.value === "online";
  const locationField = document.querySelector("#interview-location-field");
  const meetingField = document.querySelector("#interview-meeting-field");
  locationField.hidden = isOnline;
  meetingField.hidden = !isOnline;
  interviewForm.elements.location.required = !isOnline;
  interviewForm.elements.meetingUrl.required = isOnline;
}

function openInterviewModal(jobId, candidateId) {
  const applicant = jobApplicants.find(function (item) {
    return item.jobId === jobId && item.candidateId === candidateId;
  });
  if (!applicant) {
    showNotice("Не удалось найти отклик на эту вакансию.", true);
    return;
  }

  selectedInterviewApplicant = applicant;
  interviewForm.reset();
  interviewForm.elements.mode.value = applicant.interviewMode || "in_person";
  interviewForm.elements.scheduledAt.min = new Date(
    Date.now() - new Date().getTimezoneOffset() * 60000
  ).toISOString().slice(0, 16);
  interviewForm.elements.scheduledAt.value = applicant.interviewScheduledAt || "";
  interviewForm.elements.location.value = applicant.interviewLocation || "";
  interviewForm.elements.meetingUrl.value = applicant.interviewMeetingUrl || "";
  interviewForm.elements.message.value = applicant.interviewMessage || "";
  document.querySelector("#interview-modal-job").textContent =
    applicant.jobTitle + " — " + applicant.name;
  document.querySelector("#interview-modal-title").textContent =
    applicant.interviewId ? "Изменить приглашение" : "Пригласить на собеседование";
  updateInterviewModeFields();
  interviewModal.hidden = false;
}

function renderInterviewNotifications() {
  interviewsList.innerHTML = interviews.map(function (interview) {
    const meetingDetails = interview.mode === "online"
      ? `<a class="text-link" href="${escapeHtml(interview.meetingUrl)}" target="_blank" rel="noopener noreferrer">Открыть конференцию в Zoom</a>`
      : `<p class="card-meta"><strong>Место встречи:</strong> ${escapeHtml(interview.location)}</p>`;
    const message = interview.message
      ? `<p class="card-description">${escapeHtml(interview.message)}</p>`
      : "";
    return `<article class="application-card">
      <div class="card-top">
        <span class="tag">${interview.mode === "online" ? "Онлайн — Zoom" : "Очно"}</span>
        <span class="card-date">${escapeHtml(formatInterviewTime(interview.scheduledAt))}</span>
      </div>
      <h3>${escapeHtml(interview.jobTitle)}</h3>
      <p class="card-company">${escapeHtml(interview.employerCompanyName || interview.companyName)}</p>
      <p class="card-meta">${escapeHtml(interview.jobCity)} · ${escapeHtml(interview.jobCategory)}</p>
      ${meetingDetails}
      ${message}
    </article>`;
  }).join("");
  document.querySelector("#interviews-empty").hidden = interviews.length > 0;
  interviewCount.textContent = String(interviews.length);
  interviewCount.hidden = interviews.length === 0;
}

function renderJobApplicants() {
  const filter = document.querySelector("#applicant-job-filter");
  const selectedJobId = filter.value;
  const employerJobs = jobs.filter(function (job) {
    return job.isMine;
  });
  filter.innerHTML = '<option value="">Все мои вакансии</option>' +
    employerJobs.map(function (job) {
      return `<option value="${escapeHtml(job.id)}">${escapeHtml(job.title)} · ${escapeHtml(job.city)} · ${escapeHtml(job.category)}</option>`;
    }).join("");
  if (employerJobs.some(function (job) { return job.id === selectedJobId; })) {
    filter.value = selectedJobId;
  }

  const activeJobId = filter.value;
  const visibleApplicants = jobApplicants.filter(function (applicant) {
    return !activeJobId || applicant.jobId === activeJobId;
  });
  document.querySelector("#job-applicants-list").innerHTML =
    visibleApplicants.map(function (applicant) {
      return `<article class="worker-card">
        <div class="card-top">
          <span class="tag">${escapeHtml(applicant.jobTitle)}</span>
          <span class="card-date">${escapeHtml(applicant.applicationDate)}</span>
        </div>
        <p class="card-meta">${escapeHtml(applicant.jobCity)} · ${escapeHtml(applicant.jobCategory)}</p>
        <h3>${escapeHtml(applicant.name)}</h3>
        <p class="card-company">${escapeHtml(applicant.profession)}</p>
        <p class="card-meta">Город: ${escapeHtml(applicant.city)} · Опыт: ${escapeHtml(applicant.experience || "не указан")}</p>
        <p class="card-description"><strong>Навыки:</strong> ${escapeHtml(applicant.skills)}</p>
        <div class="job-actions">
          <button class="small-button" type="button" data-interview-job-id="${escapeHtml(applicant.jobId)}" data-interview-candidate-id="${escapeHtml(applicant.candidateId)}">
            ${applicant.interviewId ? "Изменить приглашение" : "Написать кандидату"}
          </button>
          <a class="text-link" href="mailto:${escapeHtml(applicant.email)}">Email</a>
        </div>
      </article>`;
    }).join("");
  document.querySelector("#job-applicants-empty").hidden = visibleApplicants.length > 0;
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
  const isComplete = Boolean(
    profile.profession && profile.city && profile.skills && profile.about
  );
  profileSummary.innerHTML = "<strong>Резюме сохранено</strong><p>" +
    escapeHtml(profile.name) + " — " + escapeHtml(profile.profession) + ", " + escapeHtml(profile.city) + ".</p>";
  profileSummary.hidden = !isComplete;
}

async function refreshInterviewNotifications() {
  try {
    const state = await apiRequest("/api/bootstrap");
    if (!state.user || state.user.role !== "seeker") return;
    if (!Array.isArray(state.interviews)) {
      throw new Error("Сервер использует старую версию API. Перезапусти его через VS Code (F5).");
    }
    interviews = state.interviews;
    renderInterviewNotifications();
  } catch (error) {
    showApiError(error);
  }
}

function showView(name) {
  const allowedViews = currentUser.role === "admin"
    ? ["jobs", "blacklist"]
    : currentUser.role === "employer"
      ? ["jobs", "workers", "post-job", "blacklist"]
      : ["jobs", "favorites", "profile", "applications", "blacklist"];
  if (!allowedViews.includes(name)) {
    showNotice("Этот раздел доступен для другого типа аккаунта.", true);
    return;
  }
  document.querySelectorAll(".page-section").forEach(function (section) {
    section.hidden = section.id !== "view-" + name;
  });
  document.querySelectorAll(".nav-link").forEach(function (button) {
    button.classList.toggle("is-active", button.dataset.view === name);
  });
  document.querySelector("#view-" + name).scrollIntoView({ behavior: "smooth" });
  if (name === "profile") refreshInterviewNotifications();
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
  const contractDetails = document.querySelector("#modal-contract");
  if (job.employmentType === "contract") {
    contractDetails.textContent =
      `Контракт на ${job.contractDurationMonths} мес. · ` +
      (job.contractRenewable ? "можно продлить" : "продление не предусмотрено") +
      `\nУсловия работодателя: ${job.employerTerms}\nУсловия работника: ${job.workerTerms}`;
    contractDetails.hidden = false;
  } else {
    contractDetails.textContent = "";
    contractDetails.hidden = true;
  }
  document.querySelector("#modal-description").textContent = job.description;
  document.querySelector("#modal-email").href = "mailto:" + job.email;
  const alreadyApplied = applications.some(function (item) {
    return item.jobId === job.id;
  });
  const applyButton = document.querySelector("#apply-button");
  const profileIsComplete = profile &&
    profile.profession && profile.city && profile.skills && profile.about;
  applyButton.hidden = currentUser.role !== "seeker";
  applyButton.disabled = alreadyApplied;
  applyButton.textContent = alreadyApplied
    ? "Вы уже откликнулись"
    : profileIsComplete ? "Откликнуться" : "Сначала заполнить резюме";
  modal.hidden = false;
}

function setAuthMode(mode) {
  const isRegister = mode === "register";
  registerForm.hidden = !isRegister;
  loginForm.hidden = isRegister;
  document.querySelector("#auth-title").textContent = isRegister
    ? "Создай аккаунт"
    : "С возвращением";
  document.querySelectorAll("[data-auth-mode]").forEach(function (button) {
    button.classList.toggle("is-active", button.dataset.authMode === mode);
  });
  authNotice.textContent = "";
  authNotice.classList.remove("is-visible", "is-error");
}

function updateCompanyField() {
  const isEmployer = registerRole.value === "employer";
  companyField.hidden = !isEmployer;
  companyField.querySelector("input").required = isEmployer;
}

function updateRoleControls() {
  const allowedViews = currentUser.role === "admin"
    ? ["jobs", "blacklist"]
    : currentUser.role === "employer"
      ? ["jobs", "workers", "post-job", "blacklist"]
      : ["jobs", "favorites", "profile", "applications", "blacklist"];
  document.querySelectorAll(".nav-link[data-view]").forEach(function (button) {
    button.hidden = !allowedViews.includes(button.dataset.view);
  });
  document.querySelectorAll(".feature-strip [data-roles]").forEach(function (item) {
    item.hidden = item.dataset.roles !== currentUser.role;
  });
  const roleNames = { employer: "Работодатель", seeker: "Соискатель", admin: "Администратор" };
  const roleName = roleNames[currentUser.role];
  const displayName = currentUser.role === "employer"
    ? currentUser.companyName
    : currentUser.name;
  document.querySelector("#account-label").textContent = displayName + " · " + roleName;
  const companyInput = document.querySelector("#job-form").elements.company;
  companyInput.value = currentUser.role === "employer" ? currentUser.companyName || "" : "";
  blacklistForm.hidden = currentUser.role !== "admin";
}

function renderState(state) {
  if (!Array.isArray(state.jobApplicants) || !Array.isArray(state.interviews) ||
      !Array.isArray(state.blacklist)) {
    throw new Error("Сервер использует старую версию API. Останови его и запусти заново через VS Code (F5).");
  }
  jobs = state.jobs;
  workers = state.workers;
  jobApplicants = state.jobApplicants;
  interviews = state.interviews;
  applications = state.applications;
  favoriteJobIds = state.favorites;
  blacklistEntries = state.blacklist;
  profile = state.profile;
  renderJobs();
  renderFavorites();
  renderWorkers();
  renderJobApplicants();
  renderApplications();
  renderProfile();
  renderInterviewNotifications();
  renderBlacklist();
  showView("jobs");
}

async function loadApplication() {
  try {
    let state = await apiRequest("/api/bootstrap");
    if (!state.user) {
      currentUser = null;
      appShell.hidden = true;
      authScreen.hidden = false;
      return;
    }

    currentUser = state.user;
    authScreen.hidden = true;
    appShell.hidden = false;
    updateRoleControls();
    await migrateLocalData(currentUser.role);
    state = await apiRequest("/api/bootstrap");
    if (!state.user) {
      currentUser = null;
      appShell.hidden = true;
      authScreen.hidden = false;
      return;
    }
    currentUser = state.user;
    updateRoleControls();
    renderState(state);
  } catch (error) {
    showApiError(error);
  }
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
document.querySelector("#applicant-job-filter").addEventListener("change", renderJobApplicants);
employmentType.addEventListener("change", updateContractFields);

blacklistForm.addEventListener("submit", async function (event) {
  event.preventDefault();
  if (!blacklistForm.reportValidity()) return;
  const payload = {
    targetType: blacklistForm.elements.targetType.value,
    targetName: blacklistForm.elements.targetName.value.trim(),
    reason: blacklistForm.elements.reason.value.trim()
  };
  try {
    const response = await apiRequest("/api/blacklist", jsonRequest("POST", payload));
    blacklistEntries = response.blacklist;
    blacklistForm.reset();
    renderBlacklist();
    showNotice("Запись добавлена в общий чёрный список.", false);
  } catch (error) {
    showApiError(error);
  }
});

blacklistList.addEventListener("click", async function (event) {
  const button = event.target.closest("[data-blacklist-delete]");
  if (!button) return;
  try {
    const response = await apiRequest(
      "/api/blacklist/" + encodeURIComponent(button.dataset.blacklistDelete),
      { method: "DELETE" }
    );
    blacklistEntries = response.blacklist;
    renderBlacklist();
    showNotice("Блокировка снята.", false);
  } catch (error) {
    showApiError(error);
  }
});

function handleJobListClick(event) {
  const favoriteButton = event.target.closest("[data-favorite-id]");
  if (favoriteButton) {
    toggleFavorite(favoriteButton.dataset.favoriteId);
    return;
  }

  const detailsButton = event.target.closest("[data-job-id]");
  if (detailsButton) openJob(detailsButton.dataset.jobId);
}
jobsList.addEventListener("click", handleJobListClick);
favoritesList.addEventListener("click", handleJobListClick);
document.querySelector("#job-applicants-list").addEventListener("click", function (event) {
  const button = event.target.closest("[data-interview-job-id]");
  if (button) {
    openInterviewModal(
      button.dataset.interviewJobId,
      button.dataset.interviewCandidateId
    );
  }
});
document.querySelector("#modal-close").addEventListener("click", function () {
  modal.hidden = true;
});
document.querySelector("#interview-modal-close").addEventListener("click", function () {
  interviewModal.hidden = true;
});
modal.addEventListener("click", function (event) {
  if (event.target === modal) modal.hidden = true;
});
interviewModal.addEventListener("click", function (event) {
  if (event.target === interviewModal) interviewModal.hidden = true;
});
document.addEventListener("keydown", function (event) {
  if (event.key === "Escape") {
    modal.hidden = true;
    interviewModal.hidden = true;
  }
});
interviewMode.addEventListener("change", updateInterviewModeFields);

interviewForm.addEventListener("submit", async function (event) {
  event.preventDefault();
  if (!interviewForm.reportValidity()) return;
  if (!selectedInterviewApplicant) {
    showNotice("Сначала выбери отклик на вакансию.", true);
    return;
  }

  const payload = {
    jobId: selectedInterviewApplicant.jobId,
    candidateId: selectedInterviewApplicant.candidateId,
    mode: interviewForm.elements.mode.value,
    scheduledAt: interviewForm.elements.scheduledAt.value,
    location: interviewForm.elements.location.value.trim(),
    meetingUrl: interviewForm.elements.meetingUrl.value.trim(),
    message: interviewForm.elements.message.value.trim()
  };
  try {
    const response = await apiRequest(
      "/api/interviews",
      jsonRequest("POST", payload)
    );
    selectedInterviewApplicant.interviewId = response.interview.id;
    selectedInterviewApplicant.interviewMode = response.interview.mode;
    selectedInterviewApplicant.interviewScheduledAt = response.interview.scheduledAt;
    selectedInterviewApplicant.interviewLocation = response.interview.location;
    selectedInterviewApplicant.interviewMeetingUrl = response.interview.meetingUrl;
    selectedInterviewApplicant.interviewMessage = response.interview.message;
    renderJobApplicants();
    interviewModal.hidden = true;
    showNotice("Приглашение на собеседование отправлено кандидату.", false);
  } catch (error) {
    showApiError(error);
  }
});

document.querySelector("#apply-button").addEventListener("click", async function () {
  const profileIsComplete = profile &&
    profile.profession && profile.city && profile.skills && profile.about;
  if (!profileIsComplete) {
    modal.hidden = true;
    showNotice("Сначала заполни резюме, чтобы откликнуться.", false);
    showView("profile");
    return;
  }

  try {
    const response = await apiRequest(
      "/api/applications",
      jsonRequest("POST", { jobId: selectedJobId })
    );
    applications = applications.concat(response.application);
    renderApplications();
    modal.hidden = true;
    showNotice("Отклик сохранён. Его можно посмотреть в разделе «Мои отклики».", false);
  } catch (error) {
    showApiError(error);
  }
});

document.querySelectorAll("[data-auth-mode]").forEach(function (button) {
  button.addEventListener("click", function () {
    setAuthMode(button.dataset.authMode);
  });
});
registerRole.addEventListener("change", updateCompanyField);
registerForm.addEventListener("submit", async function (event) {
  event.preventDefault();
  if (!registerForm.reportValidity()) return;

  const payload = {
    name: registerForm.elements.name.value.trim(),
    email: registerForm.elements.email.value.trim(),
    password: registerForm.elements.password.value,
    role: registerRole.value,
    companyName: registerForm.elements.companyName.value.trim()
  };
  try {
    await apiRequest("/api/auth/register", jsonRequest("POST", payload));
    registerForm.reset();
    updateCompanyField();
    await loadApplication();
    showNotice("Аккаунт создан.", false);
  } catch (error) {
    showApiError(error);
  }
});
loginForm.addEventListener("submit", async function (event) {
  event.preventDefault();
  if (!loginForm.reportValidity()) return;

  const payload = {
    email: loginForm.elements.email.value.trim(),
    password: loginForm.elements.password.value
  };
  try {
    await apiRequest("/api/auth/login", jsonRequest("POST", payload));
    loginForm.reset();
    await loadApplication();
  } catch (error) {
    showApiError(error);
  }
});
document.querySelector("#logout-button").addEventListener("click", async function () {
  try {
    await apiRequest("/api/auth/logout", jsonRequest("POST", {}));
    currentUser = null;
    appShell.hidden = true;
    authScreen.hidden = false;
    setAuthMode("login");
    showNotice("Ты вышел из аккаунта.", false);
  } catch (error) {
    showApiError(error);
  }
});

profileForm.addEventListener("submit", async function (event) {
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
  try {
    const response = await apiRequest("/api/profile", jsonRequest("PUT", newProfile));
    profile = response.profile;
    renderProfile();
    renderWorkers();
    showNotice("Резюме сохранено и добавлено в каталог кандидатов.", false);
  } catch (error) {
    showApiError(error);
  }
});

document.querySelector("#job-form").addEventListener("submit", async function (event) {
  event.preventDefault();
  const form = event.currentTarget;
  if (!form.reportValidity()) return;

  const newJob = {
    title: form.elements.title.value.trim(),
    company: form.elements.company.value.trim(),
    city: form.elements.city.value.trim(),
    category: form.elements.category.value,
    salary: Number(form.elements.salary.value),
    email: form.elements.email.value.trim(),
    description: form.elements.description.value.trim(),
    employmentType: form.elements.employmentType.value,
    contractDurationMonths: form.elements.employmentType.value === "contract"
      ? Number(form.elements.contractDurationMonths.value)
      : 0,
    contractRenewable: form.elements.employmentType.value === "contract" &&
      form.elements.contractRenewable.value === "yes",
    employerTerms: form.elements.employmentType.value === "contract"
      ? form.elements.employerTerms.value.trim()
      : "",
    workerTerms: form.elements.employmentType.value === "contract"
      ? form.elements.workerTerms.value.trim()
      : ""
  };
  if (!newJob.title || !newJob.company || !newJob.city || !newJob.salary ||
      !newJob.email || !newJob.description) {
    showNotice("Проверь поля вакансии и укажи зарплату.", true);
    return;
  }

  try {
    const response = await apiRequest("/api/jobs", jsonRequest("POST", newJob));
    jobs = [response.job].concat(jobs);
    form.reset();
    form.elements.company.value = currentUser.companyName;
    updateContractFields();
    renderJobApplicants();
    renderJobs();
    showNotice("Вакансия опубликована и появилась в списке.", false);
    showView("jobs");
  } catch (error) {
    showApiError(error);
  }
});

updateCompanyField();
updateContractFields();
loadApplication();
