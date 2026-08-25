// Текущий ID уязвимости, для которой открыта модалка
let currentFindingId = null;

// ===== ЗАГРУЗКА ДЕТАЛЕЙ =====
function loadDetails(findingId) {
    currentFindingId = findingId;
    const modalBody = document.getElementById('modal-body-content');
    modalBody.innerHTML = '<div class="text-center"><div class="spinner-border" role="status"><span class="visually-hidden">Загрузка...</span></div></div>';
    const modal = new bootstrap.Modal(document.getElementById('findingDetailModal'));
    modal.show();

    fetch(`/findings/${findingId}/details_json/`)
        .then(response => response.json())
        .then(data => {
            let html = `
                <h5>${data.rule_name}</h5>
                <p><strong>ID правила:</strong> ${data.rule_id}</p>
                <p><strong>Файл:</strong> ${data.file_path}</p>
                <p><strong>Строка:</strong> ${data.start_line || '—'}</p>
                <p><strong>Серьёзность:</strong> ${data.severity || '—'}</p>
                <p><strong>Достоверность:</strong> ${data.confidence || '—'}</p>
                <p><strong>Статус:</strong> <span class="badge bg-${data.status_class}" id="modal-status-badge">${data.status_display}</span></p>
                <p><strong>Дата создания:</strong> ${data.created_at}</p>
                <hr>
                <p><strong>Сообщение:</strong> ${data.message}</p>
            `;
            if (data.recommendation) {
                html += `<p><strong>Рекомендация (Recommendation):</strong> ${data.recommendation}</p>`;
            }
            if (data.rule_description) {
                html += `<p><strong>Описание правила:</strong> ${data.rule_description}</p>`;
            }
            if (data.snippet) {
                html += `<div class="code-block"><strong>Фрагмент кода (Snippet):</strong><pre><code>${data.snippet}</code></pre></div>`;
            }
            if (data.fixed_code) {
                html += `<div class="code-block"><strong>Исправленный код (Fixed Code):</strong><pre><code>${data.fixed_code}</code></pre></div>`;
            }

            // Добавляем блок для комментариев
            html += `
                <hr>
                <h5>Комментарии</h5>
                <div id="comments-container">
                    <!-- Сюда загружаются комментарии -->
                </div>
            `;

            modalBody.innerHTML = html;

            // Загружаем комментарии для этого finding
            loadComments(findingId);

            // --- ВСТАВКА КНОПОК СТАТУСА В ЗАВИСИМОСТИ ОТ ПРАВ ---
            const userAccessLevel = window.userAccessLevel || 'readonly';
            let buttonsHtml = '';
            if (userAccessLevel === 'full' || userAccessLevel === 'appsec') {
                buttonsHtml = `
                    <button class="btn btn-warning" onclick="changeStatus(this, 'confirmed')">Подтвердить</button>
                    <button class="btn btn-danger" onclick="changeStatus(this, 'false_positive')">Ложное срабатывание</button>
                    <button class="btn btn-duplicate" onclick="changeStatus(this, 'duplicate')">Дублирование</button>
                    <button class="btn btn-closed" onclick="changeStatus(this, 'closed')">Закрыта</button>
                    <button class="btn btn-outline-secondary" onclick="changeStatus(this, 'new')">Вернуть в новую</button>
                `;
            } else {
                buttonsHtml = `<span class="text-muted">Нет прав на изменение статуса</span>`;
            }
            const buttonsContainer = document.getElementById('modal-status-buttons');
            if (buttonsContainer) {
                buttonsContainer.innerHTML = buttonsHtml;
            }
        })
        .catch(error => {
            modalBody.innerHTML = `<div class="alert alert-danger">Ошибка загрузки деталей: ${error}</div>`;
        });
}

// ===== СМЕНА СТАТУСА (AJAX) =====
function changeStatus(button, status) {
    if (!currentFindingId) return;
    button.disabled = true;
    button.textContent = '...';

    fetch(`/findings/${currentFindingId}/status/${status}/`, {
        method: 'POST',
        headers: {
            'X-CSRFToken': getCookie('csrftoken'),
            'X-Requested-With': 'XMLHttpRequest',
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({})
    })
    .then(response => {
        if (!response.ok) {
            return response.text().then(text => { throw new Error(text); });
        }
        return response.json();
    })
    .then(data => {
        if (data.success) {
            const badge = document.getElementById('modal-status-badge');
            if (badge) {
                badge.textContent = data.status_display;
                badge.className = `badge bg-${data.status_class}`;
            }
            const rowBadge = document.getElementById(`status-badge-${currentFindingId}`);
            if (rowBadge) {
                rowBadge.textContent = data.status_display;
                rowBadge.className = `badge status-badge bg-${data.status_class}`;
            }
            button.disabled = false;
            button.textContent = status === 'confirmed' ? 'Подтвердить' : (status === 'false_positive' ? 'Ложное срабатывание' : 'Вернуть в новую');
        } else {
            alert('Ошибка изменения статуса: ' + (data.error || 'Неизвестная ошибка'));
            button.disabled = false;
            button.textContent = status === 'confirmed' ? 'Подтвердить' : (status === 'false_positive' ? 'Ложное срабатывание' : 'Вернуть в новую');
        }
    })
    .catch(error => {
        alert('Ошибка сети: ' + error.message);
        button.disabled = false;
        button.textContent = status === 'confirmed' ? 'Подтвердить' : (status === 'false_positive' ? 'Ложное срабатывание' : 'Вернуть в новую');
    });
}

// ===== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ =====
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

// ===== КОММЕНТАРИИ =====

// Загрузка комментариев для текущей уязвимости
function loadComments(findingId) {
    const container = document.getElementById('comments-container');
    if (!container) return;
    container.innerHTML = '<div class="text-center"><div class="spinner-border spinner-border-sm" role="status"><span class="visually-hidden">Загрузка...</span></div></div>';

    fetch(`/comments/finding/${findingId}/`)
        .then(response => response.json())
        .then(comments => {
            if (comments.length === 0) {
                container.innerHTML = '<p class="text-muted">Нет комментариев.</p>';
            } else {
                let html = '<ul class="list-unstyled">';
                comments.forEach(c => {
                    html += `
                        <li class="border-bottom pb-2 mb-2" id="comment-${c.id}">
                            <div class="d-flex justify-content-between">
                                <strong>${c.author}</strong>
                                <small class="text-muted">${c.created_at}</small>
                            </div>
                            <div class="comment-text" id="comment-text-${c.id}">${c.text}</div>
                            <div class="comment-actions mt-1">
                                <button class="btn btn-sm btn-outline-secondary" onclick="editComment(${c.id})">Редактировать</button>
                                <button class="btn btn-sm btn-outline-danger" onclick="deleteComment(${c.id})">Удалить</button>
                            </div>
                            <div class="comment-edit-form" id="comment-edit-form-${c.id}" style="display:none; margin-top:5px;">
                                <textarea class="form-control" rows="2" id="edit-text-${c.id}">${c.text}</textarea>
                                <button class="btn btn-sm btn-primary mt-1" onclick="saveComment(${c.id})">Сохранить</button>
                                <button class="btn btn-sm btn-secondary mt-1" onclick="cancelEdit(${c.id})">Отмена</button>
                            </div>
                        </li>
                    `;
                });
                html += '</ul>';
                container.innerHTML = html;
            }

            // Добавляем форму для нового комментария
            // Проверяем, авторизован ли пользователь
            const isAuth = window.userIsAuthenticated === true;

            let authorField = '';
            if (!isAuth) {
                authorField = `
                    <div class="mb-2">
                        <input type="text" class="form-control" id="comment-author" placeholder="Ваше имя" value="Аноним">
                    </div>
                `;
            }

            container.innerHTML += `
                <div class="mt-3">
                    <h6>Добавить комментарий</h6>
                    ${authorField}
                    <div class="mb-2">
                        <textarea class="form-control" id="comment-text" rows="2" placeholder="Текст комментария"></textarea>
                    </div>
                    <button class="btn btn-primary btn-sm" onclick="addComment(${findingId})">Отправить</button>
                </div>
            `;
        })
        .catch(error => {
            container.innerHTML = `<div class="alert alert-danger">Ошибка загрузки комментариев: ${error}</div>`;
        });
}

// Добавление комментария
function addComment(findingId) {
    const text = document.getElementById('comment-text').value.trim();
    if (!text) {
        alert('Введите текст комментария.');
        return;
    }

    const isAuth = window.userIsAuthenticated === true;
    const payload = { text: text };

    if (!isAuth) {
        const authorInput = document.getElementById('comment-author');
        if (!authorInput) {
            alert('Ошибка: поле для имени не найдено.');
            return;
        }
        const author = authorInput.value.trim();
        if (!author) {
            alert('Введите ваше имя.');
            return;
        }
        payload.author = author;
    }

    fetch(`/comments/create/${findingId}/`, {
        method: 'POST',
        headers: {
            'X-CSRFToken': getCookie('csrftoken'),
            'Content-Type': 'application/json',
        },
        body: JSON.stringify(payload)
    })
    .then(response => {
        if (!response.ok) return response.json().then(err => { throw new Error(err.error || 'Ошибка') });
        return response.json();
    })
    .then(() => {
        document.getElementById('comment-text').value = '';
        if (!isAuth) {
            const authorInput = document.getElementById('comment-author');
            if (authorInput) authorInput.value = 'Аноним';
        }
        loadComments(findingId);
    })
    .catch(error => {
        alert('Ошибка добавления: ' + error.message);
    });
}

// Редактирование (показать форму)
function editComment(commentId) {
    const textDiv = document.getElementById(`comment-text-${commentId}`);
    const formDiv = document.getElementById(`comment-edit-form-${commentId}`);
    if (textDiv && formDiv) {
        textDiv.style.display = 'none';
        formDiv.style.display = 'block';
        const actions = document.querySelector(`#comment-${commentId} .comment-actions`);
        if (actions) actions.style.display = 'none';
    }
}

// Отмена редактирования
function cancelEdit(commentId) {
    const textDiv = document.getElementById(`comment-text-${commentId}`);
    const formDiv = document.getElementById(`comment-edit-form-${commentId}`);
    if (textDiv && formDiv) {
        textDiv.style.display = 'block';
        formDiv.style.display = 'none';
        const actions = document.querySelector(`#comment-${commentId} .comment-actions`);
        if (actions) actions.style.display = 'block';
    }
}

// Сохранение отредактированного
function saveComment(commentId) {
    const text = document.getElementById(`edit-text-${commentId}`).value.trim();
    if (!text) {
        alert('Текст не может быть пустым.');
        return;
    }
    fetch(`/comments/edit/${commentId}/`, {
        method: 'PUT',
        headers: {
            'X-CSRFToken': getCookie('csrftoken'),
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ text })
    })
    .then(response => {
        if (!response.ok) return response.json().then(err => { throw new Error(err.error || 'Ошибка') });
        return response.json();
    })
    .then(updated => {
        const textDiv = document.getElementById(`comment-text-${commentId}`);
        if (textDiv) textDiv.textContent = updated.text;
        cancelEdit(commentId);
    })
    .catch(error => {
        alert('Ошибка обновления: ' + error.message);
    });
}

// Удаление комментария
function deleteComment(commentId) {
    if (!confirm('Удалить комментарий?')) return;
    fetch(`/comments/delete/${commentId}/`, {
        method: 'DELETE',
        headers: {
            'X-CSRFToken': getCookie('csrftoken'),
        }
    })
    .then(response => {
        if (!response.ok) throw new Error('Ошибка удаления');
        return response.json();
    })
    .then(() => {
        const el = document.getElementById(`comment-${commentId}`);
        if (el) el.remove();
        // Если комментариев не осталось, показываем сообщение
        const container = document.getElementById('comments-container');
        const items = container.querySelectorAll('li');
        if (items.length === 0 && container) {
            if (currentFindingId) loadComments(currentFindingId);
        }
    })
    .catch(error => {
        alert('Ошибка удаления: ' + error.message);
    });
}

// ===== ИНИЦИАЛИЗАЦИЯ =====
document.addEventListener('DOMContentLoaded', function() {
    // Обработчики для ссылок/кнопок "Детали"
    document.querySelectorAll('.finding-detail-link').forEach(function(element) {
        element.addEventListener('click', function(e) {
            e.preventDefault();
            const findingId = this.getAttribute('data-finding-id');
            if (findingId) {
                loadDetails(findingId);
            }
        });
    });

    // Поиск в чекбоксах фильтров
    document.querySelectorAll('.filter-search-input').forEach(function(input) {
        input.addEventListener('keyup', function() {
            const target = this.getAttribute('data-target');
            const container = document.getElementById(target + '-checkboxes');
            const query = this.value.toLowerCase();
            const checkboxes = container.querySelectorAll('.form-check');
            checkboxes.forEach(function(item) {
                const label = item.querySelector('.form-check-label');
                if (label) {
                    const text = label.textContent.toLowerCase();
                    item.style.display = text.includes(query) ? '' : 'none';
                }
            });
        });
    });
});