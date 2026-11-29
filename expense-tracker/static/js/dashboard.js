// Fetch chart data from Flask JSON endpoints and render Chart.js charts
document.addEventListener("DOMContentLoaded", () => {
    const container = document.getElementById("dashboard-charts");
    if (!container) return;

    const month = container.dataset.month;
    const year = container.dataset.year;
    const query = `month=${encodeURIComponent(month)}&year=${encodeURIComponent(year)}`;

    const palette = [
        "#0d6efd",
        "#198754",
        "#ffc107",
        "#dc3545",
        "#6f42c1",
        "#0dcaf0",
        "#fd7e14",
        "#6c757d",
    ];

    // Load category breakdown doughnut chart
    fetch(`/api/charts/category-spending?${query}`)
        .then((res) => res.json())
        .then((data) => {
            const canvas = document.getElementById("categoryChart");
            const emptyMsg = document.getElementById("categoryEmpty");

            if (!data.labels || data.labels.length === 0) {
                canvas.classList.add("d-none");
                emptyMsg.classList.remove("d-none");
                return;
            }

            new Chart(canvas, {
                type: "doughnut",
                data: {
                    labels: data.labels,
                    datasets: [
                        {
                            data: data.values,
                            backgroundColor: data.labels.map(
                                (_, idx) => palette[idx % palette.length]
                            ),
                        },
                    ],
                },
                options: {
                    responsive: true,
                    plugins: {
                        legend: {
                            position: "bottom",
                        },
                    },
                },
            });
        })
        .catch((err) => console.error("Failed to load category chart:", err));

    // Load last 6 months bar chart
    fetch(`/api/charts/monthly-spending?${query}`)
        .then((res) => res.json())
        .then((data) => {
            const canvas = document.getElementById("monthlyChart");
            const emptyMsg = document.getElementById("monthlyEmpty");

            const hasData = data.values && data.values.some((val) => val > 0);
            if (!hasData) {
                canvas.classList.add("d-none");
                emptyMsg.classList.remove("d-none");
                return;
            }

            new Chart(canvas, {
                type: "bar",
                data: {
                    labels: data.labels,
                    datasets: [
                        {
                            label: "Total Spent",
                            data: data.values,
                            backgroundColor: "#212529",
                            borderRadius: 4,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    scales: {
                        y: {
                            beginAtZero: true,
                        },
                    },
                    plugins: {
                        legend: {
                            display: false,
                        },
                    },
                },
            });
        })
        .catch((err) => console.error("Failed to load monthly chart:", err));
});
