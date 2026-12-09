// Za vsako skupino svoja vprašanja (privzeta vprašanja pošlje strežnik)

const questions = JSON.parse(
    document.getElementById("privzetaVprasanja").textContent
);

// Ključ za shranjevanje seje v brskalniku
const KLJUC_SEJE = "trenutkiZaVedno";


// HTML elementi

const homeScreen = document.getElementById("homeScreen");
const consentScreen = document.getElementById("consentScreen");
const recordScreen = document.getElementById("recordScreen");
const reviewScreen = document.getElementById("reviewScreen");
const finishScreen = document.getElementById("finishScreen");

const personCards = document.querySelectorAll(".person-card");

const consentCheckbox = document.getElementById("consentCheckbox");
const consentButton = document.getElementById("consentButton");
const consentBackButton = document.getElementById("consentBackButton");

const camera = document.getElementById("camera");
const cameraPlaceholder = document.getElementById("cameraPlaceholder");

const question = document.getElementById("question");
const currentNumber = document.getElementById("currentNumber");
const questionIndex = document.getElementById("questionIndex");

const editQuestionButton = document.getElementById("editQuestionButton");
const editQuestionForm = document.getElementById("editQuestionForm");
const editQuestionInput = document.getElementById("editQuestionInput");
const editQuestionCount = document.getElementById("editQuestionCount");
const cancelQuestionButton = document.getElementById("cancelQuestionButton");
const resetQuestionButton = document.getElementById("resetQuestionButton");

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

const reviewList = document.getElementById("reviewList");
const createVideoButton = document.getElementById("createVideoButton");

const processingBox = document.getElementById("processingBox");
const downloadArea = document.getElementById("downloadArea");
const downloadButton = document.getElementById("downloadButton");
const newVideoButton = document.getElementById("newVideoButton");


// Spremenljivke

let selectedGroup = null;
let sessionQuestions = [];
let currentQuestion = 0;
let stream = null;
let mediaRecorder = null;
let recordedChunks = [];
let recordedVideos = [];
let pendingVideo = null;
let reviewMode = false;
let timerInterval = null;
let remainingTime = 90;
let isRecording = false;
let isUploading = false;
let isProcessing = false;
let sessionId = crypto.randomUUID();
let finalVideoURL = null;
let videoURLs = [];

const originalProcessingHTML = processingBox.innerHTML;


// Shranjevanje seje, da se lahko uporabnik vrne na stran

function shraniSejo() {

    try {

        localStorage.setItem(KLJUC_SEJE, JSON.stringify({

            sessionId: sessionId,

            skupina: selectedGroup,

            vprasanja: sessionQuestions

        }));

    }

    catch (error) {

        console.warn("Seje ni bilo mogoče shraniti:", error);

    }

}


function preberiSejo() {

    try {

        return JSON.parse(localStorage.getItem(KLJUC_SEJE));

    }

    catch (error) {

        return null;

    }

}


function pozabiSejo() {

    try {

        localStorage.removeItem(KLJUC_SEJE);

    }

    catch (error) {

        console.warn(error);

    }

}


// Izbira skupine oseb

personCards.forEach(card => {

    card.addEventListener("click", () => {

        selectedGroup = card.dataset.group;
        sessionQuestions = [...questions[selectedGroup]];
        currentQuestion = 0;
        reviewMode = false;

        sessionId = crypto.randomUUID();

        pocistiPosnetke();
        finalVideoURL = null;

        processingBox.innerHTML = originalProcessingHTML;

        processingBox.classList.remove("hidden");
        downloadArea.classList.add("hidden");

        // Pred snemanjem je potrebno soglasje
        consentCheckbox.checked = false;
        consentButton.disabled = true;

        changeScreen(consentScreen);

        consentCheckbox.focus();

    });

});


// Soglasje

consentCheckbox.addEventListener("change", () => {

    consentButton.disabled = !consentCheckbox.checked;

});


consentButton.addEventListener("click", async () => {

    if (!consentCheckbox.checked) {

        return;

    }

    changeScreen(recordScreen);

    showQuestion();

    await startCamera();

});


consentBackButton.addEventListener("click", () => {

    selectedGroup = null;

    changeScreen(homeScreen);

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

    if (stream) {

        camera.srcObject = stream;

        return;

    }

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

    question.textContent = sessionQuestions[currentQuestion];

    const number = currentQuestion + 1;

    currentNumber.textContent = number;

    questionIndex.textContent = number;

    const progress = number * 20;

    progressFill.style.width = progress + "%";

    progressText.textContent = progress + " %";

    if (reviewMode) {

        nextButton.textContent = "Shrani in nazaj na pregled →";

    }

    else if (number === 5) {

        nextButton.textContent = "Na pregled odgovorov →";

    }

    else {

        nextButton.textContent = "Naslednje vprašanje →";

    }

    backButton.textContent = reviewMode ? "← Pregled" : "← Nazaj";

    pendingVideo = null;

    zapriUrejanje();

    resetRecordingUI();

}


// Urejanje vprašanja

function zapriUrejanje() {

    editQuestionForm.classList.add("hidden");

    question.classList.remove("hidden");

    editQuestionButton.classList.toggle("hidden", isRecording);

}


function posodobiStevec() {

    editQuestionCount.textContent =
        editQuestionInput.value.length + " / " + editQuestionInput.maxLength;

}


editQuestionButton.addEventListener("click", () => {

    if (isRecording) {

        return;

    }

    editQuestionInput.value = sessionQuestions[currentQuestion];

    posodobiStevec();

    question.classList.add("hidden");

    editQuestionButton.classList.add("hidden");

    editQuestionForm.classList.remove("hidden");

    editQuestionInput.focus();

});


editQuestionInput.addEventListener("input", posodobiStevec);


editQuestionInput.addEventListener("keydown", event => {

    // Enter shrani, Shift + Enter ni potreben pri kratkem vprašanju
    if (event.key === "Enter") {

        event.preventDefault();

        editQuestionForm.requestSubmit();

    }

});


editQuestionForm.addEventListener("submit", event => {

    event.preventDefault();

    const besedilo = editQuestionInput.value.replace(/\s+/g, " ").trim();

    if (!besedilo) {

        alert("Vprašanje ne sme biti prazno.");

        return;

    }

    sessionQuestions[currentQuestion] = besedilo;

    question.textContent = besedilo;

    zapriUrejanje();

    editQuestionButton.focus();

});


cancelQuestionButton.addEventListener("click", () => {

    zapriUrejanje();

    editQuestionButton.focus();

});


resetQuestionButton.addEventListener("click", () => {

    editQuestionInput.value = questions[selectedGroup][currentQuestion];

    posodobiStevec();

    editQuestionInput.focus();

});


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

        zapriUrejanje();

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

    pendingVideo = new Blob(

        recordedChunks,

        {

            type: mediaRecorder.mimeType || "video/webm"

        }

    );

    statusTitle.textContent = "Odgovor je posnet";

    statusText.textContent =
        "Če si z odgovorom zadovoljen/a, lahko nadaljuješ.";

    recordButton.classList.add("hidden");

    retryButton.classList.remove("hidden");

    nextButton.classList.remove("hidden");

    editQuestionButton.classList.remove("hidden");

    recordButton.disabled = false;

    timerElement.textContent = "01:30";

}


// Ponovno snemanje

retryButton.addEventListener("click", () => {

    if (isUploading) {

        return;

    }

    pendingVideo = null;

    resetRecordingUI();

});


// Naslednje vprašanje

nextButton.addEventListener("click", async () => {

    if (isUploading || isProcessing) {

        return;

    }

    const videoBlob = pendingVideo;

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

        recordedVideos[currentQuestion] = videoBlob;

        pendingVideo = null;

        if (reviewMode || currentQuestion >= 4) {

            showReview();

        }

        else {

            currentQuestion++;

            showQuestion();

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

    editQuestionButton.classList.remove("hidden");

    recordButton.disabled = false;

    recordButtonText.textContent = "Začni snemanje";

    statusTitle.textContent = "Si pripravljen/a?";

    statusText.textContent =
        "Ko si pripravljen/a, pritisni spodnji gumb. Posnetek je lahko dolg največ minuto in pol.";

}


// Pregled vseh petih odgovorov pred montažo

function pocistiPosnetke() {

    videoURLs.forEach(url => URL.revokeObjectURL(url));

    videoURLs = [];

    recordedVideos = [];

    pendingVideo = null;

}


function showReview() {

    reviewMode = false;

    reviewList.innerHTML = "";

    videoURLs.forEach(url => URL.revokeObjectURL(url));

    videoURLs = [];

    sessionQuestions.forEach((besedilo, i) => {

        const item = document.createElement("li");
        item.className = "review-item";

        const video = document.createElement("video");
        video.className = "review-video";
        video.controls = true;
        video.playsInline = true;
        video.preload = "metadata";

        if (recordedVideos[i]) {

            const url = URL.createObjectURL(recordedVideos[i]);

            videoURLs.push(url);

            // #t=0.1 prikaže prvo sličico namesto črnega zaslona
            video.src = url + "#t=0.1";

        }

        const info = document.createElement("div");
        info.className = "review-info";

        const label = document.createElement("span");
        label.className = "question-label";
        label.textContent = "VPRAŠANJE " + (i + 1);

        const text = document.createElement("p");
        text.textContent = besedilo;

        const again = document.createElement("button");
        again.type = "button";
        again.className = "secondary-button review-again";
        again.textContent = "↻ Posnemi ponovno";
        again.setAttribute(
            "aria-label",
            "Posnemi ponovno odgovor na vprašanje " + (i + 1)
        );

        again.addEventListener("click", () => {

            reviewMode = true;

            currentQuestion = i;

            changeScreen(recordScreen);

            showQuestion();

            startCamera();

        });

        info.append(label, text, again);

        item.append(video, info);

        reviewList.appendChild(item);

    });

    changeScreen(reviewScreen);

    createVideoButton.focus();

}


createVideoButton.addEventListener("click", async () => {

    if (isProcessing) {

        return;

    }

    // Ustavimo predvajanje vseh posnetkov
    reviewList.querySelectorAll("video")
        .forEach(video => video.pause());

    await finishRecording();

});


// Zaključek vseh petih vprašanj

async function finishRecording() {

    stopCamera();

    shraniSejo();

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

    prikaziObdelavo();

    try {

        const response = await fetch("/montaza", {

            method: "POST",

            headers: {

                "Content-Type": "application/json"

            },

            body: JSON.stringify({

                session_id: sessionId,

                vprasanja: sessionQuestions

            })

        });

        const zacetek = await response.json();

        if (!response.ok || !zacetek.success) {

            throw new Error(
                zacetek.error || "Montaža videa ni uspela."
            );

        }

        await pocakajInPrikazi();

    }

    catch (error) {

        prikaziNapako(error);

    }

    finally {

        isProcessing = false;

    }

}


// Okno z obdelavo

function prikaziObdelavo() {

    newVideoButton.classList.add("hidden");

    processingBox.innerHTML = `
        <div class="loader"></div>

        <div>

            <strong>Ustvarjamo tvoj video...</strong>

            <p>
                Umetna inteligenca odstranjuje nepotrebne
                tišine, združuje posnetke in ustvarja podnapise.
            </p>

            <p class="processing-stage" aria-live="polite">
                Pošiljam zahtevo ...
            </p>

            <p>
                Obdelava lahko traja nekaj časa. Stran lahko zapreš
                in se vrneš kasneje v tem brskalniku.
            </p>

        </div>
    `;

}


async function pocakajInPrikazi() {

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


function prikaziNapako(error) {

    console.error("Napaka pri AI montaži:", error);

    processingBox.classList.remove("hidden");

    newVideoButton.classList.remove("hidden");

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


// Preverjanje stanja montaže

async function pocakajNaMontazo() {

    let napake = 0;

    while (true) {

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

            await new Promise(resolve => setTimeout(resolve, 5000));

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

        const stopnja = processingBox.querySelector(".processing-stage");

        if (stopnja && result.stopnja) {

            stopnja.textContent = result.stopnja;

        }

        await new Promise(resolve => setTimeout(resolve, 3000));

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

    newVideoButton.classList.remove("hidden");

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


// Nov video: pozabimo prejšnjo sejo

newVideoButton.addEventListener("click", () => {

    pozabiSejo();

    pocistiPosnetke();

    selectedGroup = null;

    currentQuestion = 0;

    finalVideoURL = null;

    sessionId = crypto.randomUUID();

    changeScreen(homeScreen);

});


// Gumb nazaj

backButton.addEventListener("click", () => {

    if (isUploading || isProcessing) {

        return;

    }

    // Med popravljanjem odgovora se vrnemo na pregled
    if (reviewMode) {

        if (isRecording) {

            mediaRecorder.onstop = null;

            mediaRecorder.stop();

            isRecording = false;

        }

        pendingVideo = null;

        resetRecordingUI();

        showReview();

        return;

    }

    const confirmBack = confirm(

        "Če greš nazaj, boš prekinil/a trenutno snemanje. Ali želiš nadaljevati?"

    );

    if (confirmBack) {

        stopCamera();

        pocistiPosnetke();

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


// Ob nalaganju strani nadaljujemo prejšnjo montažo

async function nadaljujSejo() {

    const seja = preberiSejo();

    if (!seja || !seja.sessionId) {

        return;

    }

    let response;
    let result;

    try {

        response = await fetch("/stanje/" + encodeURIComponent(seja.sessionId));

        result = await response.json();

    }

    catch (error) {

        // Strežnik trenutno ni dosegljiv, sejo obdržimo
        console.warn("Stanja montaže ni bilo mogoče preveriti:", error);

        return;

    }

    if (!response.ok) {

        // Montaže ni več (npr. izbrisana po 24 urah)
        pozabiSejo();

        return;

    }

    sessionId = seja.sessionId;

    selectedGroup = seja.skupina;

    sessionQuestions = Array.isArray(seja.vprasanja)
        ? seja.vprasanja
        : [...(questions[selectedGroup] || [])];

    changeScreen(finishScreen);

    if (result.stanje === "koncano") {

        finalVideoURL = new URL(

            result.download_url,

            window.location.origin

        ).href;

        videoFinished(finalVideoURL);

        return;

    }

    if (result.stanje === "napaka") {

        prikaziNapako(new Error(result.error || "Montaža videa ni uspela."));

        return;

    }

    isProcessing = true;

    prikaziObdelavo();

    try {

        await pocakajInPrikazi();

    }

    catch (error) {

        prikaziNapako(error);

    }

    finally {

        isProcessing = false;

    }

}


nadaljujSejo();
