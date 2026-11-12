// DocConvert - giữ nguyên menu ba gạch; bổ sung gọi backend PDF -> Word.
const fileInput = document.getElementById("fileInput");
const chooseButton = document.getElementById("chooseFile");
const dropzone = document.getElementById("dropzone");
const fileStatus = document.getElementById("fileStatus");
const toolCards = document.querySelectorAll(".tool-card");
const convertButton = document.getElementById("convertButton");
const convertHelp = document.getElementById("convertHelp");

let selectedFile = null;
let selectedMode = "pdf-to-word";
let isConverting = false;

// MENU BA GẠCH (giữ nguyên chức năng bản trước)
const menuToggle = document.getElementById("menuToggle");
const mobileMenu = document.getElementById("mobileMenu");

function closeMenu() {
    mobileMenu.classList.remove("is-open");
    menuToggle.setAttribute("aria-expanded", "false");
    menuToggle.setAttribute("aria-label", "Mở menu");
}

menuToggle.addEventListener("click", function () {
    const isOpen = mobileMenu.classList.toggle("is-open");
    menuToggle.setAttribute("aria-expanded", String(isOpen));
    menuToggle.setAttribute("aria-label", isOpen ? "Đóng menu" : "Mở menu");
});

mobileMenu.querySelectorAll("a").forEach(function (link) {
    link.addEventListener("click", closeMenu);
});

document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") closeMenu();
});

window.addEventListener("resize", function () {
    if (window.innerWidth > 1100) closeMenu();
});

function updateConvertButton() {
    const supported = selectedMode === "pdf-to-word";
    convertButton.disabled = !selectedFile || !supported || isConverting;
    convertButton.textContent = isConverting ? "Đang chuyển đổi..." : "Chuyển đổi sang Word";
    chooseButton.disabled = isConverting;
    fileInput.disabled = isConverting;
    toolCards.forEach(function (card) { card.disabled = isConverting; });
    convertHelp.textContent = supported
        ? "PDF có văn bản, tối đa 20 MB và 100 trang. Chưa hỗ trợ PDF scan."
        : "Công cụ này sẽ được xây dựng ở giai đoạn tiếp theo.";
}

// Nhận tệp từ hộp thoại hoặc kéo thả; kiểm tra trước khi gửi lên server.
function checkFile(file) {
    if (isConverting) return;
    selectedFile = null;
    if (!file) {
        fileStatus.textContent = "Bạn chưa chọn tệp.";
        updateConvertButton();
        return;
    }

    const extensionList = fileInput.accept.toLowerCase().split(",").map(function (x) { return x.trim(); });
    const name = file.name.toLowerCase();
    if (!extensionList.some(function (ext) { return name.endsWith(ext); })) {
        fileStatus.textContent = "Sai định dạng. Vui lòng chọn đúng loại tệp.";
    } else if (file.size === 0) {
        fileStatus.textContent = "Tệp đang trống.";
    } else if (file.size > 20 * 1024 * 1024) {
        fileStatus.textContent = "Tệp vượt quá 20 MB.";
    } else if (selectedMode !== "pdf-to-word") {
        fileStatus.textContent = "Công cụ này chưa được hỗ trợ. Hãy chọn PDF sang Word.";
    } else {
        selectedFile = file;
        fileStatus.textContent = "Đã chọn: " + file.name + ". Nhấn Chuyển đổi sang Word.";
    }
    updateConvertButton();
}

chooseButton.addEventListener("click", function (event) {
    event.stopPropagation();
    fileInput.click();
});

dropzone.addEventListener("click", function (event) {
    if (isConverting) return;
    if (event.target !== chooseButton && event.target !== fileInput) fileInput.click();
});

dropzone.addEventListener("keydown", function (event) {
    if (!isConverting && event.target === dropzone && (event.key === "Enter" || event.key === " ")) {
        event.preventDefault();
        fileInput.click();
    }
});

fileInput.addEventListener("change", function () {
    checkFile(fileInput.files[0]);
});

dropzone.addEventListener("dragover", function (event) {
    event.preventDefault();
    if (!isConverting) dropzone.classList.add("drag-over");
});

dropzone.addEventListener("dragleave", function () {
    dropzone.classList.remove("drag-over");
});

dropzone.addEventListener("drop", function (event) {
    event.preventDefault();
    dropzone.classList.remove("drag-over");
    if (isConverting) return;
    if (event.dataTransfer.files.length !== 1) {
        selectedFile = null;
        fileStatus.textContent = "Chỉ được chọn một tệp mỗi lần.";
        updateConvertButton();
        return;
    }
    // File thả không cần gán vào fileInput.files; dùng trực tiếp selectedFile.
    checkFile(event.dataTransfer.files[0]);
});

// Khi đổi công cụ, bỏ file cũ để tránh gửi sai định dạng.
toolCards.forEach(function (card) {
    card.addEventListener("click", function () {
        if (isConverting) return;
        toolCards.forEach(function (item) { item.classList.remove("active"); });
        card.classList.add("active");
        selectedMode = card.dataset.mode;
        selectedFile = null;
        fileInput.value = "";
        fileInput.accept = card.dataset.accept;
        document.getElementById("pageTitle").textContent = card.dataset.title;
        fileStatus.textContent = selectedMode === "pdf-to-word"
            ? "" : "Công cụ này đang được phát triển.";
        updateConvertButton();
        document.getElementById("tai-tep").scrollIntoView({ behavior: "smooth" });
    });
});

// Gửi tệp PDF lên Flask -> nhận DOCX -> tạo đường dẫn tải xuống.
convertButton.addEventListener("click", async function () {
    if (isConverting || !selectedFile || selectedMode !== "pdf-to-word") return;

    const file = selectedFile;
    isConverting = true;
    updateConvertButton();
    fileStatus.textContent = "Đang chuyển đổi, vui lòng đợi...";

    const data = new FormData();
    data.append("file", file);
    data.append("mode", selectedMode);

    try {
        const response = await fetch("/api/convert", { method: "POST", body: data });
        if (!response.ok) {
            const errorData = await response.json().catch(function () { return {}; });
            throw new Error(errorData.error || "Không thể chuyển đổi tệp.");
        }

        const resultBlob = await response.blob();
        const url = URL.createObjectURL(resultBlob);
        const link = document.createElement("a");
        link.href = url;
        link.download = file.name.replace(/\.[^.]+$/, "") + ".docx";
        document.body.appendChild(link);
        link.click();
        link.remove();
        // Giải phóng bộ nhớ sau khi trình duyệt bắt đầu tải.
        window.setTimeout(function () { URL.revokeObjectURL(url); }, 3000);
        fileStatus.textContent = "Thành công! File Word đã được tải về.";
    } catch (error) {
        fileStatus.textContent = "Lỗi: " + error.message;
    } finally {
        isConverting = false;
        updateConvertButton();
    }
});

updateConvertButton();
