'use strict';

/*
 * Интерфейс информационной системы «Калорийность питания пациентов».
 * Данные хранятся не в браузере, а в базе PostgreSQL: страница
 * обращается к серверу Flask по адресам /api/... (fetch, формат JSON).
 *
 * Части файла:
 *   1. Обращение к API и общие функции
 *   2. Вкладки
 *   3. Врачи: добавление, поиск по специальности, удаление
 *   4. Пациенты
 *   5. Расчёт калорийности приёма пищи
 *   6. История расчётов и экспорт в CSV
 *   7. Запуск
 */

// ======================= 1. API и общие функции =======================

const API_URL = '/api';

/** Ошибка ответа сервера: текст, подробности по полям и код HTTP. */
class ApiError extends Error {
  constructor(message, details, status) {
    super(message);
    this.details = details || {};
    this.status = status;
  }
}

/**
 * Отправить запрос к API и вернуть разобранный JSON.
 * При ответе с ошибкой (4xx, 5xx) выбрасывает ApiError.
 */
async function api(path, options = {}) {
  const settings = {
    method: options.method || 'GET',
    headers: { 'Content-Type': 'application/json' }
  };
  if (options.body !== undefined) {
    settings.body = JSON.stringify(options.body);
  }

  let response;
  try {
    response = await fetch(API_URL + path, settings);
  } catch (networkError) {
    throw new ApiError(
      'Сервер не отвечает. Запустите его командой python backend/app.py',
      null, 0);
  }

  if (response.status === 204) {
    return null; // успешное удаление: тела ответа нет
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const message = (data && data.error) || `Ошибка ${response.status}`;
    throw new ApiError(message, data && data.details, response.status);
  }
  return data;
}

/** Создать элемент с текстом. textContent безопаснее innerHTML. */
function createElement(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined && text !== null) {
    element.textContent = text;
  }
  if (className) {
    element.className = className;
  }
  return element;
}

/** Показать сообщение под формой; успешные скрываются через 3 секунды. */
function showMessage(box, text, isError = false, details = {}) {
  box.replaceChildren(createElement('span', text));
  const problems = Object.values(details);
  if (problems.length > 0) {
    const list = createElement('ul');
    problems.forEach(problem => list.append(createElement('li', problem)));
    box.append(list);
  }
  box.classList.toggle('message-error', isError);
  box.hidden = false;

  clearTimeout(box.hideTimer);
  if (!isError) {
    box.hideTimer = setTimeout(() => { box.hidden = true; }, 3000);
  }
}

const statusBox = document.getElementById('status');

/**
 * Общая обработка ошибок: если недоступен сервер или база (код 0, 503),
 * показываем баннер вверху страницы, иначе — сообщение у формы.
 */
function handleError(error, messageBox) {
  if (!(error instanceof ApiError) || error.status === 0
      || error.status >= 500) {
    console.error(error); // ошибки 4xx — ожидаемые, их видит пользователь
    statusBox.textContent = error.message;
    statusBox.hidden = false;
    return;
  }
  if (messageBox) {
    showMessage(messageBox, error.message, true, error.details);
  } else {
    alert(error.message);
  }
}

/** Значения полей формы в виде объекта { name: value }. */
function formToObject(form) {
  const data = {};
  new FormData(form).forEach((value, key) => {
    data[key] = typeof value === 'string' ? value.trim() : value;
  });
  return data;
}

/** Число из строки: запятая допускается, как в задании 1. */
function parseNumber(text) {
  const value = Number(String(text).replace(',', '.'));
  return Number.isFinite(value) ? value : NaN;
}

/** 136.165 -> «136,2» */
function formatKcal(value) {
  return Number(value).toLocaleString('ru-RU', {
    minimumFractionDigits: 1, maximumFractionDigits: 1
  });
}

/** Возраст со словом: 1 год, 3 года, 41 год, 36 лет, 12 лет. */
function formatAge(age) {
  const lastTwo = age % 100;
  const last = age % 10;
  let word = 'лет';
  if (lastTwo < 11 || lastTwo > 14) {
    if (last === 1) {
      word = 'год';
    } else if (last >= 2 && last <= 4) {
      word = 'года';
    }
  }
  return `${age} ${word}`;
}

/** «2026-12-10T08:15» -> «10.12.2026 08:15» */
function formatDateTime(isoText) {
  const [datePart, timePart = ''] = isoText.split('T');
  const [year, month, day] = datePart.split('-');
  return `${day}.${month}.${year} ${timePart.slice(0, 5)}`.trim();
}

/** Заполнить <select> списком, сохранив первый пункт-подсказку. */
function fillSelect(select, items, getValue, getLabel) {
  const selected = select.value;
  const placeholder = select.options[0] && select.options[0].value === ''
    ? select.options[0] : null;
  select.replaceChildren();
  if (placeholder) {
    select.append(placeholder);
  }
  items.forEach(item => {
    const option = createElement('option', getLabel(item));
    option.value = getValue(item);
    select.append(option);
  });
  // Если выбранный ранее пункт ещё есть в списке — оставляем его
  if ([...select.options].some(option => option.value === selected)) {
    select.value = selected;
  }
}

/** Кнопка «Удалить» для строки таблицы или карточки. */
function createDeleteButton(title, onClick) {
  const button = createElement('button', 'Удалить', 'delete');
  button.type = 'button';
  button.title = title;
  button.addEventListener('click', onClick);
  return button;
}

// Данные, загруженные с сервера
let doctors = [];
let patients = [];
let history = [];

// ============================= 2. Вкладки =============================

const tabs = document.querySelectorAll('.tab');

tabs.forEach(tab => {
  tab.addEventListener('click', () => {
    tabs.forEach(other => {
      const isActive = other === tab;
      other.classList.toggle('active', isActive);
      other.setAttribute('aria-selected', String(isActive));
      document.getElementById('tab-' + other.dataset.tab).hidden = !isActive;
    });
    if (tab.dataset.tab === 'history') {
      loadHistory();
    }
  });
});

// ============================== 3. Врачи ==============================

const addForm = document.getElementById('add-form');
const addMessage = document.getElementById('add-message');
const searchForm = document.getElementById('search-form');
const resultsBox = document.getElementById('results');
let lastQuery = '';

/** Загрузить всех врачей и обновить выпадающие списки «Врач». */
async function loadDoctors() {
  doctors = await api('/doctors');
  document.querySelectorAll('.doctor-select').forEach(select => {
    fillSelect(select, doctors, doctor => doctor.id,
      doctor => `${doctor.full_name} (${doctor.specialty})`);
  });
}

addForm.addEventListener('submit', async (event) => {
  event.preventDefault(); // страница не перезагружается
  try {
    const doctor = await api('/doctors', {
      method: 'POST', body: formToObject(addForm)
    });
    addForm.reset();
    showMessage(addMessage, 'Врач добавлен: ' + doctor.full_name);
    await loadDoctors();
    await searchDoctors(lastQuery);
  } catch (error) {
    handleError(error, addMessage);
  }
});

/** Поиск врачей по специальности на сервере (?specialty=...). */
async function searchDoctors(query) {
  lastQuery = query;
  const found = await api('/doctors?specialty=' + encodeURIComponent(query));
  renderDoctorResults(found);
}

function renderDoctorResults(found) {
  resultsBox.replaceChildren(); // очищаем предыдущие результаты
  if (found.length === 0) {
    resultsBox.append(createElement('p', 'Ничего не найдено', 'hint'));
    return;
  }
  found.forEach(doctor => {
    const item = createElement('div', null, 'result-item');
    const info = createElement('div');
    info.append(
      createElement('strong', doctor.full_name),
      createElement('span', `${doctor.specialty} · Кабинет ${doctor.cabinet}`
        + ` · ${doctor.reception_time}`)
    );
    const deleteButton = createDeleteButton('Удалить врача',
      () => deleteDoctor(doctor));
    item.append(info, deleteButton);
    resultsBox.append(item);
  });
}

async function deleteDoctor(doctor) {
  const question = `Удалить врача ${doctor.full_name}?\n`
    + 'Его пациенты останутся без лечащего врача.';
  if (!confirm(question)) {
    return;
  }
  try {
    await api('/doctors/' + doctor.id, { method: 'DELETE' });
    await Promise.all([loadDoctors(), loadPatients()]);
    await searchDoctors(lastQuery);
  } catch (error) {
    handleError(error);
  }
}

searchForm.addEventListener('submit', (event) => {
  event.preventDefault();
  const query = searchForm.elements.query.value.trim();
  searchDoctors(query).catch(error => handleError(error));
});

document.getElementById('show-all').addEventListener('click', () => {
  searchForm.reset();
  searchDoctors('').catch(error => handleError(error));
});

// ============================ 4. Пациенты =============================

const patientForm = document.getElementById('patient-form');
const patientMessage = document.getElementById('patient-message');
const patientsBody = document.querySelector('#patients-table tbody');

// Дата рождения не может быть позже сегодняшнего дня
patientForm.elements.birth_date.max = new Date().toISOString().slice(0, 10);

/** Загрузить пациентов, перерисовать таблицу и списки «Пациент». */
async function loadPatients() {
  patients = await api('/patients');
  renderPatients();
  const label = patient => `${patient.full_name}, ${formatAge(patient.age)}`;
  fillSelect(document.getElementById('meal-patient'), patients,
    patient => patient.id, label);
  fillSelect(document.getElementById('history-patient'), patients,
    patient => patient.id, label);
}

function renderPatients() {
  patientsBody.replaceChildren();
  if (patients.length === 0) {
    const row = createElement('tr');
    const cell = createElement('td', 'Пациентов пока нет', 'hint');
    cell.colSpan = 6;
    row.append(cell);
    patientsBody.append(row);
    return;
  }
  patients.forEach(patient => {
    const row = createElement('tr');
    const actions = createElement('td');
    actions.append(createDeleteButton('Удалить пациента',
      () => deletePatient(patient)));
    row.append(
      createElement('td', patient.full_name),
      createElement('td', formatAge(patient.age)),
      createElement('td', patient.sex),
      createElement('td', patient.policy_number),
      createElement('td', patient.doctor_name || '—'),
      actions
    );
    patientsBody.append(row);
  });
}

patientForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  const data = formToObject(patientForm);
  data.doctor_id = data.doctor_id ? Number(data.doctor_id) : null;
  try {
    const patient = await api('/patients', { method: 'POST', body: data });
    patientForm.reset();
    showMessage(patientMessage, 'Пациент добавлен: ' + patient.full_name);
    await loadPatients();
  } catch (error) {
    handleError(error, patientMessage);
  }
});

async function deletePatient(patient) {
  const question = `Удалить пациента ${patient.full_name}?\n`
    + 'Все его расчёты калорийности тоже будут удалены.';
  if (!confirm(question)) {
    return;
  }
  try {
    await api('/patients/' + patient.id, { method: 'DELETE' });
    await loadPatients();
  } catch (error) {
    handleError(error);
  }
}

// ============================= 5. Расчёт ==============================

// Те же ограничения, что проверяет сервер (backend/validators.py)
const MAX_MASS_G = 5000;
const MAX_KCAL_PER_100G = 900;
const GRAMS_PER_PORTION_UNIT = 100;

const mealForm = document.getElementById('meal-form');
const mealPatient = document.getElementById('meal-patient');
const mealDoctor = document.getElementById('meal-doctor');
const productForm = document.getElementById('product-form');
const productMessage = document.getElementById('product-message');
const productsBody = document.querySelector('#products-table tbody');
const productsEmpty = document.getElementById('products-empty');
const mealTotal = document.getElementById('meal-total');
const mealMessage = document.getElementById('meal-message');
const saveButton = document.getElementById('save-meal');

// Продукты текущего приёма пищи (ещё не сохранённые)
let products = [];

/**
 * Калорийность одного продукта — та же формула, что в задании 1.
 * Здесь она нужна только для предварительного итога на экране:
 * сохраняемое значение пересчитывает сервер.
 */
function calculateProductCalories(mass, kcalPer100g) {
  return mass * kcalPer100g / GRAMS_PER_PORTION_UNIT;
}

// При выборе пациента подставляем его лечащего врача
mealPatient.addEventListener('change', () => {
  const patient = patients.find(item => String(item.id) === mealPatient.value);
  if (patient && patient.doctor_id) {
    mealDoctor.value = String(patient.doctor_id);
  }
});

productForm.addEventListener('submit', (event) => {
  event.preventDefault();
  const data = formToObject(productForm);
  const mass = parseNumber(data.mass_g);
  const kcal = parseNumber(data.kcal_per_100g);

  const problems = [];
  if (!data.name) {
    problems.push('Введите название продукта');
  }
  if (!(mass > 0 && mass <= MAX_MASS_G)) {
    problems.push(`Масса: число больше 0 и не больше ${MAX_MASS_G} г`);
  }
  if (!(kcal > 0 && kcal <= MAX_KCAL_PER_100G)) {
    problems.push('Ккал на 100 г: число больше 0 и не больше '
      + MAX_KCAL_PER_100G);
  }
  if (problems.length > 0) {
    showMessage(productMessage, 'Проверьте продукт:', true, problems);
    return;
  }

  productMessage.hidden = true;
  products.push({ name: data.name, mass_g: mass, kcal_per_100g: kcal });
  renderProducts();
  productForm.reset();
  productForm.elements.name.focus();
});

function renderProducts() {
  productsBody.replaceChildren();
  let total = 0;
  products.forEach((product, index) => {
    const kcal = calculateProductCalories(product.mass_g,
      product.kcal_per_100g);
    total += kcal;

    const row = createElement('tr');
    const actions = createElement('td');
    actions.append(createDeleteButton('Убрать продукт', () => {
      products.splice(index, 1);
      renderProducts();
    }));
    row.append(
      createElement('td', product.name),
      createElement('td', String(product.mass_g).replace('.', ','), 'num'),
      createElement('td', String(product.kcal_per_100g).replace('.', ','),
        'num'),
      createElement('td', formatKcal(kcal), 'num'),
      actions
    );
    productsBody.append(row);
  });
  mealTotal.textContent = formatKcal(total);
  productsEmpty.hidden = products.length > 0;
}

saveButton.addEventListener('click', async () => {
  if (!mealForm.reportValidity()) {
    return; // браузер сам подсветит невыбранного пациента
  }
  if (products.length === 0) {
    showMessage(mealMessage, 'Добавьте хотя бы один продукт', true);
    return;
  }

  const data = formToObject(mealForm);
  const body = {
    patient_id: Number(data.patient_id),
    doctor_id: data.doctor_id ? Number(data.doctor_id) : null,
    meal_type: data.meal_type,
    products: products
  };

  saveButton.disabled = true;
  try {
    const saved = await api('/measurements', { method: 'POST', body });
    products = [];
    renderProducts();
    showMessage(mealMessage, `Сохранено: ${saved.patient_name}, `
      + `${saved.meal_type} — ${formatKcal(saved.total_kcal)} ккал`);
  } catch (error) {
    handleError(error, mealMessage);
  } finally {
    saveButton.disabled = false;
  }
});

// ===================== 6. История расчётов и CSV ======================

const historyPatient = document.getElementById('history-patient');
const historyBody = document.querySelector('#history-table tbody');
const historySummary = document.getElementById('history-summary');

/** Состав блюда одной строкой: «Гречка 150 г, Курица 120,5 г». */
function describeProducts(items) {
  return items
    .map(item => `${item.name} ${String(item.mass_g).replace('.', ',')} г`)
    .join(', ');
}

async function loadHistory() {
  const patientId = historyPatient.value;
  const query = patientId ? '?patient_id=' + patientId : '';
  try {
    history = await api('/measurements' + query);
    renderHistory();
  } catch (error) {
    handleError(error);
  }
}

function renderHistory() {
  historyBody.replaceChildren();
  history.forEach(item => {
    const row = createElement('tr');
    const actions = createElement('td');
    actions.append(createDeleteButton('Удалить расчёт',
      () => deleteMeasurement(item)));
    row.append(
      createElement('td', formatDateTime(item.measured_at)),
      createElement('td', item.patient_name),
      createElement('td', item.doctor_name || '—'),
      createElement('td', item.meal_type),
      createElement('td', describeProducts(item.products), 'composition'),
      createElement('td', formatKcal(item.total_kcal), 'num'),
      actions
    );
    historyBody.append(row);
  });

  const sum = history.reduce((total, item) => total + item.total_kcal, 0);
  historySummary.textContent = history.length === 0
    ? 'Расчётов пока нет'
    : `Записей: ${history.length} · сумма: ${formatKcal(sum)} ккал`;
}

async function deleteMeasurement(item) {
  if (!confirm(`Удалить расчёт от ${formatDateTime(item.measured_at)}?`)) {
    return;
  }
  try {
    await api('/measurements/' + item.id, { method: 'DELETE' });
    await loadHistory();
  } catch (error) {
    handleError(error);
  }
}

historyPatient.addEventListener('change', loadHistory);

/**
 * Значение для CSV: если в тексте есть разделитель «;», кавычки или
 * перенос строки, берём его в кавычки, а кавычки внутри удваиваем.
 */
function csvField(value) {
  const text = String(value);
  if (/[";\n]/.test(text)) {
    return '"' + text.replace(/"/g, '""') + '"';
  }
  return text;
}

document.getElementById('download-csv').addEventListener('click', () => {
  if (history.length === 0) {
    alert('Нет данных для экспорта');
    return;
  }
  const header = ['Дата', 'Пациент', 'Врач', 'Приём пищи', 'Состав',
    'Ккал'].join(';');
  const rows = history.map(item => [
    formatDateTime(item.measured_at),
    item.patient_name,
    item.doctor_name || '',
    item.meal_type,
    describeProducts(item.products),
    String(item.total_kcal).replace('.', ',') // десятичная запятая для Excel
  ].map(csvField).join(';'));

  // BOM (﻿) — чтобы Excel правильно распознал кириллицу в UTF-8
  const blob = new Blob(['﻿' + header + '\n' + rows.join('\n')], {
    type: 'text/csv;charset=utf-8;'
  });
  const link = document.createElement('a');
  link.href = URL.createObjectURL(blob);
  link.download = `measurements_${new Date().toISOString().slice(0, 10)}.csv`;
  link.click();
  // Ссылку освобождаем чуть позже, чтобы браузер успел начать скачивание
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
});

// ============================= 7. Запуск ==============================

async function init() {
  if (location.protocol === 'file:') {
    statusBox.textContent = 'Страница открыта как файл. Запустите сервер '
      + '(python backend/app.py) и откройте http://localhost:5000';
    statusBox.hidden = false;
    return;
  }
  try {
    const dictionaries = await api('/dictionaries');
    fillSelect(document.getElementById('meal-type'), dictionaries.meal_types,
      type => type, type => type);
    await Promise.all([loadDoctors(), loadPatients()]);
    await searchDoctors('');
    renderProducts();
  } catch (error) {
    handleError(error);
  }
}

init();
