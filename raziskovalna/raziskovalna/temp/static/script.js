// Za vsako skupino svoja vprašanja

const questions = {

    stars: [
        "Kdaj si bil/a prvič zares ponosen/ponosna name?",
        "Kateri moj spomin iz otroštva ti je najbolj ostal v spominu?",
        "Kaj je nekaj, česar mi mogoče še nikoli nisi povedal/a?",
        "Kaj bi mi svetoval/a za prihodnost?",
        "Kaj bi želel/a, da si vedno zapomnim o tebi in najinem odnosu?"
    ],

    sorojenec: [
        "Kateri najin skupni spomin ti je najljubši?",
        "Kaj sva kot otroka najraje počela skupaj?",
        "Kateri moj trenutek te je najbolj nasmejal?",
        "Kaj najbolj ceniš pri najinem odnosu?",
        "Kaj bi želel/a, da nikoli ne pozabim?"
    ],

    stariStarsi: [
        "Katerega trenutka z mano se najraje spominjaš?",
        "Kako je izgledalo tvoje otroštvo?",
        "Kaj je najpomembnejša stvar, ki si se je naučil/a v življenju?",
        "Kaj bi mi svetoval/a za prihodnost?",
        "Kaj bi želel/a, da o tebi vedo tudi prihodnje generacije?"
    ],

    partner: [
        "Kaj si si mislil/a, ko sva se prvič spoznala?",
        "Kateri najin skupni trenutek ti je najljubši?",
        "Kaj pri meni najbolj ceniš?",
        "Kje naju vidiš čez nekaj let?",
        "Kaj bi želel/a, da se vedno spominjam o najinem odnosu?"
    ],

    prijatelj: [
        "Kako se spominjaš najinega prvega srečanja?",
        "Katera skupna dogodivščina ti je najbolj ostala v spominu?",
        "Kateri trenutek z mano te je najbolj nasmejal?",
        "Kaj najbolj ceniš pri najinem prijateljstvu?",
        "Kaj bi mi želel/a povedati za prihodnost?"
    ],

    drugo: [
        "Katerega skupnega trenutka se najraje spominjaš?",
        "Kaj pri meni najbolj ceniš?",
        "Kateri dogodek z mano ti je najbolj ostal v spominu?",
        "Kaj bi mi svetoval/a za prihodnost?",
        "Kaj bi želel/a, da si vedno zapomnim?"
    ]
};


// HTML elementi

const homeScreen = document.getElementById("homeScreen");
const recordScreen = document.getElementById("recordScreen");
const finishScreen = document.getElementById("finishScreen");

const personCards = document.querySelectorAll(".person-card");

const camera = document.getElementById("camera");
const cameraPlaceholder = document.getElementById("cameraPlaceholder");

const question = document.getElementById("question");
const currentNumber = document.getElementById("currentNumber");
const questionIndex = document.getElementById("questionIndex");

const timerElement = document.getElementById("timer");

const recordButton = document.getElementById("recordButton");
const recordButtonText = document.getElementById("recordButtonText");

const nextButton = document.getElementById("nextButton");
const retryButton = document.getElementById("retryButton");

const recordingBadge = document.getElementById("recordingBadge");

const progressFill = document.getElementById("progressFill");
const progressText = document.getElementById("progressText");

const statusTitle = document.getElementById("statusTitle");
const statusText = document.getElementById("statusText");

const backButton = document.getElementById("backButton");

const processingBox = document.getElementById("processingBox");
const downloadArea = document.getElementById("downloadArea");
const downloadButton = document.getElementById("downloadButton");


// Spremenljivke

let selectedGroup = null;
let currentQuestion = 0;
let stream = null;
let mediaRecorder = null;
let recordedChunks = [];
let recordedVideos = [];
let timerInterval = null;
let remainingTime = 90;
let isRecording = false;
let isUploading = false;
let isProcessing = false;
let sessionId = crypto.randomUUID();
let finalVideoURL = null;

const originalProcessingHTML = processingBox.innerHTML;


// Izbira skupine oseb

personCards.forEach(card => {

    card.addEventListener("click", async () => {

        selectedGroup = card.dataset.group;
        currentQuestion = 0;

        sessionId = crypto.randomUUID();

        recordedVideos = [];
        finalVideoURL = null;

        processingBox.innerHTML = originalProcessingHTML;

        processingBox.classList.remove("hidden");
        downloadArea.classList.add("hidden");

        changeScreen(recordScreen);

        showQuestion();

        await startCamera();

    });

});


// Menjava zaslona

function changeScreen(screen) {

    document.querySelectorAll(".screen")
        .forEach(item => item.classList.remove("active"));

    screen.classList.add("active");

    window.scrollTo({
        top: 0,
        behavior: "smooth"
    });

}


// Zagon kamere in mikrofona

async function startCamera() {

    try {

        cameraPlaceholder.classList.remove("hidden");

        stream = await navigator.mediaDevices.getUserMedia({

            video: {

                width: { ideal: 1280 },

                height: { ideal: 720 },

                frameRate: { ideal: 30 },

                facingMode: "user"

            },

            audio: {

                echoCancellation: true,

                noiseSuppression: true,

                autoGainControl: true

            }

        });

        camera.srcObject = stream;

        cameraPlaceholder.classList.add("hidden");

        console.log(
            "Nastavitve kamere:",
            stream.getVideoTracks()[0].getSettings()
        );

    }

    catch (error) {

        cameraPlaceholder.innerHTML = `
            <div class="camera-placeholder-icon">⚠️</div>
            <h3>Kamera ni dostopna</h3>
            <p>Dovoli uporabo kamere in mikrofona.</p>
        `;

        console.error(error);

    }

}


// Prikaz vprašanja

function showQuestion() {

    question.textContent =
        questions[selectedGroup][currentQuestion];

    const number = currentQuestion + 1;

    currentNumber.textContent = number;

    questionIndex.textContent = number;

    const progress = number * 20;

    progressFill.style.width = progress + "%";

    progressText.textContent = progress + " %";

    if (number === 5) {

        nextButton.textContent = "Ustvari spominski video →";

    }

    else {

        nextButton.textContent = "Naslednje vprašanje →";

    }

    resetRecordingUI();

}


// Gumb za začetek in konec snemanja

recordButton.addEventListener("click", () => {

    if (!isRecording) {

        startRecording();

    }

    else {

        stopRecording();

    }

});


// Začetek snemanja

function startRecording() {

    if (!stream) {

        alert("Kamera še ni pripravljena.");

        return;

    }

    recordedChunks = [];

    try {

        const options = {

            videoBitsPerSecond: 2500000,

            audioBitsPerSecond: 192000

        };

        if (MediaRecorder.isTypeSupported("video/webm;codecs=vp9,opus")) {

            options.mimeType = "video/webm;codecs=vp9,opus";

        }

        else if (MediaRecorder.isTypeSupported("video/webm;codecs=vp8,opus")) {

            options.mimeType = "video/webm;codecs=vp8,opus";

        }

        else if (MediaRecorder.isTypeSupported("video/webm")) {

            options.mimeType = "video/webm";

        }

        mediaRecorder = new MediaRecorder(stream, options);

        mediaRecorder.ondataavailable = event => {

            if (event.data.size > 0) {

                recordedChunks.push(event.data);

            }

        };

        mediaRecorder.onstop = recordingFinished;

        mediaRecorder.start();

        isRecording = true;

        recordingBadge.classList.remove("hidden");

        recordButtonText.textContent = "Ustavi snemanje";

        statusTitle.textContent = "Snemanje poteka";

        statusText.textContent =
            "Govori sproščeno. Snemanje lahko kadarkoli ustaviš.";

        startTimer();

    }

    catch (error) {

        console.error("Napaka pri snemanju:", error);

        alert("Snemanja ni bilo mogoče začeti.");

    }

}


// Časovnik

function startTimer() {

    clearInterval(timerInterval);

    remainingTime = 90;

    updateTimer();

    timerInterval = setInterval(() => {

        remainingTime--;

        updateTimer();

        if (remainingTime <= 0) {

            stopRecording();

        }

    }, 1000);

}


// Posodabljanje časovnika

function updateTimer() {

    const minutes = Math.floor(remainingTime / 60);

    const seconds = remainingTime % 60;

    timerElement.textContent =
        String(minutes).padStart(2, "0")
        +
        ":"
        +
        String(seconds).padStart(2, "0");

}


// Konec snemanja

function stopRecording() {

    if (!mediaRecorder || !isRecording) {

        return;

    }

    mediaRecorder.stop();

    clearInterval(timerInterval);

    isRecording = false;

    recordButton.disabled = true;

    recordingBadge.classList.add("hidden");

}


// Snemanje odgovora je končano

function recordingFinished() {

    const videoBlob = new Blob(

        recordedChunks,

        {

            type: mediaRecorder.mimeType || "video/webm"

        }

    );

    recordedVideos[currentQuestion] = videoBlob;

    statusTitle.textContent = "Odgovor je posnet";

    statusText.textContent =
        "Če si z odgovorom zadovoljen/a, lahko nadaljuješ.";

    recordButton.classList.add("hidden");

    retryButton.classList.remove("hidden");

    nextButton.classList.remove("hidden");

    recordButton.disabled = false;

    timerElement.textContent = "01:30";

}


// Ponovno snemanje

retryButton.addEventListener("click", () => {

    if (isUploading) {

        return;

    }

    recordedVideos[currentQuestion] = null;

    resetRecordingUI();

});


// Naslednje vprašanje

nextButton.addEventListener("click", async () => {

    if (isUploading || isProcessing) {

        return;

    }

    const videoBlob = recordedVideos[currentQuestion];

    if (!videoBlob || videoBlob.size === 0) {

        alert("Najprej posnemi odgovor.");

        return;

    }

    isUploading = true;

    nextButton.disabled = true;
    retryButton.disabled = true;
    backButton.disabled = true;

    statusTitle.textContent = "Shranjujemo odgovor...";

    statusText.textContent =
        "Videoposnetek se shranjuje na strežnik.";

    try {

        const uspesno = await uploadVideo(videoBlob);

        if (!uspesno) {

            statusTitle.textContent = "Odgovor ni shranjen";

            statusText.textContent =
                "Poskusi ponovno shraniti posnetek.";

            return;

        }

        currentQuestion++;

        if (currentQuestion < 5) {

            showQuestion();

        }

        else {

            await finishRecording();

        }

    }

    finally {

        isUploading = false;

        nextButton.disabled = false;
        retryButton.disabled = false;
        backButton.disabled = false;

    }

});


// Ponastavitev snemanja

function resetRecordingUI() {

    isRecording = false;

    remainingTime = 90;

    clearInterval(timerInterval);

    timerElement.textContent = "01:30";

    recordingBadge.classList.add("hidden");

    recordButton.classList.remove("hidden");

    retryButton.classList.add("hidden");

    nextButton.classList.add("hidden");

    recordButton.disabled = false;

    recordButtonText.textContent = "Začni snemanje";

    statusTitle.textContent = "Si pripravljen/a?";

    statusText.textContent =
        "Ko si pripravljen/a, pritisni spodnji gumb. Posnetek je lahko dolg največ minuto in pol.";

}


// Zaključek vseh petih vprašanj

async function finishRecording() {

    stopCamera();

    changeScreen(finishScreen);

    await zacniMontazo();

}


// Zagon AI montaže na Python strežniku

async function zacniMontazo() {

    if (isProcessing) {

        return;

    }

    isProcessing = true;

    finalVideoURL = null;

    processingBox.classList.remove("hidden");

    downloadArea.classList.add("hidden");

    processingBox.innerHTML = `
        <div class="loader"></div>

        <div>

            <strong>Ustvarjamo tvoj video...</strong>

            <p>
                Umetna inteligenca odstranjuje nepotrebne
                tišine, združuje posnetke in ustvarja podnapise.
            </p>

            <p>
                Obdelava lahko traja nekaj časa.
                Ne zapiraj spletne strani.
            </p>

        </div>
    `;

    try {

        const response = await fetch("/montaza", {

            method: "POST",

            headers: {

                "Content-Type": "application/json"

            },

            body: JSON.stringify({

                session_id: sessionId

            })

        });

        const zacetek = await response.json();

        if (!response.ok || !zacetek.success) {

            throw new Error(
                zacetek.error || "Montaža videa ni uspela."
            );

        }

        const result = await pocakajNaMontazo();

        if (!result.download_url) {

            throw new Error(
                "Strežnik ni vrnil povezave do videoposnetka."
            );

        }

        console.log("AI montaža končana:", result);

        finalVideoURL = new URL(

            result.download_url,

            window.location.origin

        ).href;

        videoFinished(finalVideoURL);

    }

    catch (error) {

        console.error("Napaka pri AI montaži:", error);

        processingBox.innerHTML = `
            <div>

                <strong>Pri montaži je prišlo do napake.</strong>

                <p>
                    Tvoji originalni posnetki so še vedno shranjeni.
                </p>

                <p id="montazaError"></p>

                <button
                    id="retryProcessingButton"
                    class="primary-button">

                    Poskusi ponovno

                </button>

            </div>
        `;

        document.getElementById("montazaError")
            .textContent = error.message;

        document
            .getElementById("retryProcessingButton")
            .addEventListener("click", zacniMontazo);

    }

    finally {

        isProcessing = false;

    }

}


// Preverjanje stanja montaže

async function pocakajNaMontazo() {

    let napake = 0;

    while (true) {

        await new Promise(resolve => setTimeout(resolve, 5000));

        let response;
        let result;

        try {

            response = await fetch("/stanje/" + sessionId);

            result = await response.json();

            napake = 0;

        }

        catch (error) {

            // Kratka prekinitev povezave ne sme prekiniti čakanja
            if (++napake >= 24) {

                throw new Error("Povezava s strežnikom je prekinjena.");

            }

            continue;

        }

        if (!response.ok || result.stanje === "napaka") {

            throw new Error(
                result.error || "Montaža videa ni uspela."
            );

        }

        if (result.stanje === "koncano") {

            return result;

        }

    }

}


// Ustavitev kamere

function stopCamera() {

    clearInterval(timerInterval);

    if (mediaRecorder && mediaRecorder.state !== "inactive") {

        mediaRecorder.onstop = null;

        mediaRecorder.stop();

    }

    isRecording = false;

    if (stream) {

        stream.getTracks().forEach(track => {

            track.stop();

        });

        stream = null;

    }

    camera.srcObject = null;

}


// Končni video je pripravljen

function videoFinished(videoURL) {

    processingBox.classList.add("hidden");

    downloadArea.classList.remove("hidden");

    finalVideoURL = videoURL;

    try {

        createQRCode(videoURL);

    }

    catch (error) {

        console.error("Napaka pri ustvarjanju QR kode:", error);

    }

}


// Ustvarjanje QR kode

function createQRCode(url) {

    const qrContainer = document.getElementById("qrcode");

    qrContainer.innerHTML = "";

    if (typeof QRCode === "undefined") {

        qrContainer.textContent = "QR koda ni na voljo.";

        return;

    }

    new QRCode(qrContainer, {

        text: url,

        width: 170,

        height: 170

    });

}


// Prenos končnega videoposnetka

downloadButton.addEventListener("click", () => {

    if (!finalVideoURL) {

        alert("Videoposnetek še ni pripravljen.");

        return;

    }

    const link = document.createElement("a");

    link.href = finalVideoURL;

    link.download = "trenutki_za_vedno.mp4";

    document.body.appendChild(link);

    link.click();

    link.remove();

});


// Gumb nazaj

backButton.addEventListener("click", () => {

    if (isUploading || isProcessing) {

        return;

    }

    const confirmBack = confirm(

        "Če greš nazaj, boš prekinil/a trenutno snemanje. Ali želiš nadaljevati?"

    );

    if (confirmBack) {

        stopCamera();

        recordedVideos = [];

        selectedGroup = null;

        currentQuestion = 0;

        finalVideoURL = null;

        changeScreen(homeScreen);

    }

});


// Nalaganje posameznih videoposnetkov na Flask strežnik

async function uploadVideo(videoBlob) {

    const formData = new FormData();

    const extension = videoBlob.type.includes("mp4")
        ? "mp4"
        : "webm";

    formData.append(

        "video",

        videoBlob,

        `odgovor_${currentQuestion + 1}.${extension}`

    );

    formData.append("skupina", selectedGroup);

    formData.append("vprasanje", currentQuestion + 1);

    formData.append("session_id", sessionId);

    try {

        const response = await fetch("/upload", {

            method: "POST",

            body: formData

        });

        const result = await response.json();

        if (!response.ok || !result.success) {

            throw new Error(

                result.error || "Shranjevanje videa ni uspelo."

            );

        }

        console.log("Video uspešno shranjen:", result);

        return true;

    }

    catch (error) {

        console.error("Napaka pri nalaganju videa:", error);

        alert(
            "Videoposnetka ni bilo mogoče shraniti. Poskusi znova."
        );

        return false;

    }

}