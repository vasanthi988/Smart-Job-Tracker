
function showMessage() {
    alert("Welcome to Smart Job Application Tracker!");
}

function showAddMessage() {
    alert("Next step: We will create the Add Job Application form!");
}

// Search and Filter Applications
function filterApplications() {

    const searchValue = document
        .getElementById("searchInput")
        .value.toLowerCase();

    const statusValue = document
        .getElementById("statusFilter")
        .value;

    const rows = document.querySelectorAll(
        "#applicationsTableBody tr[data-company]"
    );

    let visibleCount = 0;

    rows.forEach(function(row) {

        const company = row.dataset.company.toLowerCase();
        const role = row.dataset.role.toLowerCase();
        const status = row.dataset.status;

        const matchesSearch =
            company.includes(searchValue) ||
            role.includes(searchValue);

        const matchesStatus =
            statusValue === "All" || status === statusValue;

        if (matchesSearch && matchesStatus) {
            row.style.display = "";
            visibleCount++;
        } else {
            row.style.display = "none";
        }
    });

    const noResults = document.getElementById("noResults");

    if (noResults) {
        noResults.style.display =
            visibleCount === 0 ? "block" : "none";
    }
}


// Sort Applications
function sortApplications() {

    const sortValue = document.getElementById("sortFilter").value;

    const tbody = document.getElementById("applicationsTableBody");

    const rows = Array.from(
        tbody.querySelectorAll("tr[data-company]")
    );

    rows.sort(function(a, b) {

        if (sortValue === "newest") {
            return b.dataset.date.localeCompare(a.dataset.date);
        }

        if (sortValue === "oldest") {
            return a.dataset.date.localeCompare(b.dataset.date);
        }

        if (sortValue === "company") {
            return a.dataset.company.localeCompare(b.dataset.company);
        }

        return 0;
    });

    rows.forEach(function(row) {
        tbody.appendChild(row);
    });

    filterApplications();
}
// Dashboard Analytics Charts

document.addEventListener("DOMContentLoaded", function () {

    const chartDataElement = document.getElementById("chart-data");

    if (!chartDataElement || typeof Chart === "undefined") {
        return;
    }

    const chartData = JSON.parse(chartDataElement.textContent);

    // Application Status Pie Chart
    const statusCanvas = document.getElementById("statusChart");

    if (statusCanvas) {
        new Chart(statusCanvas, {
            type: "pie",
            data: {
                labels: ["Applied", "Interview", "Selected", "Rejected"],
                datasets: [{
                    data: chartData.status,
                    backgroundColor: [
                        "#3b82f6",
                        "#f59e0b",
                        "#22c55e",
                        "#ef4444"
                    ]
                }]
            },
            options: {
                responsive: true
            }
        });
    }

    // Monthly Applications Bar Chart
    const monthlyCanvas = document.getElementById("monthlyChart");

    if (monthlyCanvas) {
        new Chart(monthlyCanvas, {
            type: "bar",
            data: {
                labels: chartData.monthlyLabels,
                datasets: [{
                    label: "Applications",
                    data: chartData.monthlyCounts,
                    backgroundColor: "#3b82f6"
                }]
            },
            options: {
                responsive: true,
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            precision: 0
                        }
                    }
                }
            }
        });
    }

});