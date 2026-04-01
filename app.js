// ================= FIREBASE CONFIG =================
const firebaseConfig = {
    apiKey: "AIzaSyC7TV0SavkgHWGt1P53EqJeddB4WF3WZbE",
    authDomain: "animal-intrusion-detecti-409cf.firebaseapp.com",
    databaseURL: "https://animal-intrusion-detecti-409cf-default-rtdb.firebaseio.com",
    projectId: "animal-intrusion-detecti-409cf",
    storageBucket: "animal-intrusion-detecti-409cf.firebasestorage.app",
    messagingSenderId: "684350263455",
    appId: "1:684350263455:web:5036b6d24eef9937a392aa"
};

firebase.initializeApp(firebaseConfig);
const database = firebase.database();

// ================= DOM ELEMENTS =================
const totalCountEl = document.getElementById("totalCount");
const lastAnimalEl = document.getElementById("lastAnimal");
const lastTimeEl = document.getElementById("lastTime");
const detectionsDiv = document.getElementById("detections");

// ================= STATE =================
let totalCount = 0;
let animalStats = {};
let timeStats = {};

// ================= CHART SETUP =================
const barCtx = document.getElementById("barChart").getContext("2d");
const lineCtx = document.getElementById("lineChart").getContext("2d");

const barChart = new Chart(barCtx, {
    type: "bar",
    data: {
        labels: [],
        datasets: [{
            label: "Detections",
            data: [],
            backgroundColor: "#6366f1",
            borderRadius: 8
        }]
    },
    options: {
        responsive: true,
        plugins: { legend: { display: false }},
        scales: {
            x: { ticks: { color: "#9ca3af" }},
            y: { ticks: { color: "#9ca3af" }}
        }
    }
});

const lineChart = new Chart(lineCtx, {
    type: "line",
    data: {
        labels: [],
        datasets: [{
            label: "Detection Trend",
            data: [],
            borderColor: "#22d3ee",
            backgroundColor: "rgba(34,211,238,0.1)",
            fill: true,
            tension: 0.4
        }]
    },
    options: {
        responsive: true,
        plugins: { legend: { display: false }},
        scales: {
            x: { ticks: { color: "#9ca3af" }},
            y: { ticks: { color: "#9ca3af" }}
        }
    }
});

// ================= ANIMATE COUNT =================
function animateCounter(element, target) {
    let start = 0;
    const duration = 800;
    const increment = target / (duration / 16);

    const update = () => {
        start += increment;
        if (start >= target) {
            element.textContent = target;
        } else {
            element.textContent = Math.floor(start);
            requestAnimationFrame(update);
        }
    };
    update();
}

// ================= FIREBASE LISTENER =================
database.ref("detections").on("value", snapshot => {

    const data = snapshot.val();
    if (!data) return;

    const detectionsArray = Object.values(data);

    // Reset
    animalStats = {};
    timeStats = {};
    detectionsDiv.innerHTML = "";

    totalCount = detectionsArray.length;
    animateCounter(totalCountEl, totalCount);

    // Sort latest first
    detectionsArray.reverse();

    detectionsArray.forEach((item, index) => {

        // Animal stats
        animalStats[item.animal] = (animalStats[item.animal] || 0) + 1;

        // Time stats (by date)
        const date = item.time.split(" ")[0];
        timeStats[date] = (timeStats[date] || 0) + 1;

        // Latest detection
        if (index === 0) {
            lastAnimalEl.textContent = item.animal;
            lastTimeEl.textContent = item.time;
        }

        // Create detection card
        const card = document.createElement("div");
        card.className = "detection-card";

        card.innerHTML = `
            <h4>${item.animal}</h4>
            <p>Confidence: ${(item.confidence * 100).toFixed(1)}%</p>
            <small>${item.time}</small>
        `;

        card.onclick = () => openModal(item);

        detectionsDiv.appendChild(card);
    });

    updateCharts();
});

// ================= UPDATE CHARTS =================
function updateCharts() {

    // Bar chart
    barChart.data.labels = Object.keys(animalStats);
    barChart.data.datasets[0].data = Object.values(animalStats);
    barChart.update();

    // Line chart
    lineChart.data.labels = Object.keys(timeStats);
    lineChart.data.datasets[0].data = Object.values(timeStats);
    lineChart.update();
}

// ================= MODAL =================
function openModal(item) {

    const modal = document.createElement("div");
    modal.style.position = "fixed";
    modal.style.inset = "0";
    modal.style.background = "rgba(0,0,0,0.7)";
    modal.style.display = "flex";
    modal.style.alignItems = "center";
    modal.style.justifyContent = "center";
    modal.style.zIndex = "999";

    modal.innerHTML = `
        <div style="
            background:#1e293b;
            padding:30px;
            border-radius:16px;
            width:400px;
            text-align:center;
        ">
            <h2>${item.animal}</h2>
            <p>Confidence: ${(item.confidence * 100).toFixed(2)}%</p>
            <p>Detected at: ${item.time}</p>
            <img src="${item.image_url}" 
                 style="width:100%; border-radius:12px; margin-top:15px;">
            <br><br>
            <button style="
                background:#6366f1;
                color:white;
                border:none;
                padding:10px 20px;
                border-radius:8px;
                cursor:pointer;
            ">Close</button>
        </div>
    `;

    modal.querySelector("button").onclick = () => modal.remove();
    document.body.appendChild(modal);
}