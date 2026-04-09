document.addEventListener('DOMContentLoaded', function () {

    // --- Menu Hamburguer (Mobile) ---
    const hamburger = document.getElementById('hamburger');
    const navLinks = document.getElementById('nav-links');

    if (hamburger && navLinks) {
        hamburger.addEventListener('click', function () {
            navLinks.classList.toggle('open');
        });

        // Fechar menu ao clicar em um link
        navLinks.querySelectorAll('a').forEach(function (link) {
            link.addEventListener('click', function () {
                navLinks.classList.remove('open');
            });
        });
    }


    // --- Configuración de Flatpickr (Calendario) ---
    const dateInput = document.getElementById('date');
    const timeSelect = document.getElementById('time');

    // Horario de apertura: 09:00 a 20:00 (intervalos de 1 hora)
    const businessHours = [
        "09:00", "10:00", "11:00", "12:00", "13:00",
        "14:00", "15:00", "16:00", "17:00", "18:00", "19:00", "20:00"
    ];

    flatpickr(dateInput, {
        locale: "es",
        minDate: "today",
        dateFormat: "Y-m-d",
        disable: [
            function (date) {
                // Deshabilitar domingos (0)
                return (date.getDay() === 0);
            }
        ],
        onChange: function (selectedDates, dateStr, instance) {
            if (dateStr) {
                updateAvailableTimes(dateStr);
            } else {
                timeSelect.disabled = true;
                timeSelect.innerHTML = '<option value="">Selecciona fecha primero</option>';
            }
        }
    });

    // --- Función para Actualizar Horas Disponibles ---
    function updateAvailableTimes(dateStr) {
        timeSelect.disabled = true;
        timeSelect.innerHTML = '<option value="">Cargando...</option>';

        // Llamada a la API para ver qué horas están ocupadas
        fetch(`/api/availability?date=${dateStr}`)
            .then(response => response.json())
            .then(data => {
                const bookedTimes = data.booked_times || [];

                // Limpiar select
                timeSelect.innerHTML = '<option value="">Selecciona una hora</option>';

                // Generar opciones
                businessHours.forEach(time => {
                    const option = document.createElement('option');
                    option.value = time;
                    option.textContent = time;

                    // Deshabilitar si está ocupado
                    if (bookedTimes.includes(time)) {
                        option.disabled = true;
                        option.textContent += ' (Ocupado)';
                        option.classList.add('booked-option'); // Clase para estilizar si se desea
                    }

                    timeSelect.appendChild(option);
                });

                timeSelect.disabled = false;
            })
            .catch(error => {
                console.error('Error:', error);
                timeSelect.innerHTML = '<option value="">Error al cargar horas</option>';
            });
    }

    // --- Manejo del Formulario de Reserva ---
    const bookingForm = document.getElementById('booking-form');
    const bookingMessage = document.getElementById('booking-message');

    bookingForm.addEventListener('submit', function (e) {
        e.preventDefault();

        const submitBtn = bookingForm.querySelector('.submit-btn');
        const originalBtnText = submitBtn.textContent;
        submitBtn.disabled = true;
        submitBtn.textContent = 'Procesando...';

        // Recoger datos
        const formData = new FormData(bookingForm);
        const data = Object.fromEntries(formData.entries());

        fetch('/api/book', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(data),
        })
            .then(response => response.json())
            .then(result => {
                if (result.error) {
                    // Mostrar error
                    showMessage(result.error, 'error');
                } else {
                    // Éxito
                    showMessage(`¡Reserva confirmada! Te hemos enviado un correo de confirmación.`, 'success');
                    bookingForm.reset();
                    timeSelect.innerHTML = '<option value="">Selecciona fecha primero</option>';
                    timeSelect.disabled = true;
                }
            })
            .catch(error => {
                showMessage('Ocurrió un error inesperado. Por favor intenta de nuevo.', 'error');
                console.error('Error:', error);
            })
            .finally(() => {
                submitBtn.disabled = false;
                submitBtn.textContent = originalBtnText;
            });
    });

    function showMessage(msg, type) {
        bookingMessage.textContent = msg;
        bookingMessage.className = type === 'error' ? 'message-error' : 'message-success';
        bookingMessage.style.display = 'block';

        // Ocultar mensaje después de 5 segundos
        setTimeout(() => {
            bookingMessage.style.display = 'none';
        }, 5000);
    }

    // --- Animações de Scroll (Reveal) ---
    const revealObserver = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
            if (entry.isIntersecting) {
                entry.target.classList.add('visible');
                revealObserver.unobserve(entry.target);
            }
        });
    }, { threshold: 0.15 });

    document.querySelectorAll('.reveal').forEach(function (el) {
        revealObserver.observe(el);
    });
});
