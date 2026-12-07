// DocConvert - chuyển PDF -> Word, Word -> PDF, PDF -> JPG, JPG/PNG -> PDF; giữ nguyên menu ba gạch.
const fileInput = document.getElementById("fileInput");
const chooseButton = document.getElementById("chooseFile");
const dropzone = document.getElementById("dropzone");
const fileStatus = document.getElementById("fileStatus");
const fileLimitHint = document.getElementById("fileLimitHint");
const toolCards = document.querySelectorAll(".tool-card");
const convertButton = document.getElementById("convertButton");
const convertHelp = document.getElementById("convertHelp");

const SUPPORTED_MODES = ["pdf-to-word", "word-to-pdf", "pdf-to-jpg", "jpg-to-pdf"];
const MAX_TOTAL_SIZE = 20 * 1024 * 1024;
const MAX_IMAGE_COUNT = 30;

let selectedFiles = [];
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

function getTargetLabel(mode) {
    if (mode === "word-to-pdf" || mode === "jpg-to-pdf") return "PDF";
    if (mode === "pdf-to-jpg") return "JPG";
    return "Word";
}

function formatSizeMB(bytes) {
    return (bytes / (1024 * 1024)).toFixed(2) + " MB";
}

function updateConvertButton() {
    const supported = SUPPORTED_MODES.includes(selectedMode);
    convertButton.disabled = selectedFiles.length === 0 || !supported || isConverting;
    const targetName = getTargetLabel(selectedMode);
    convertButton.textContent = isConverting ? "Đang chuyển đổi..." : "Chuyển đổi sang " + targetName;
    chooseButton.disabled = isConverting;
    fileInput.disabled = isConverting;
    toolCards.forEach(function (card) { card.disabled = isConverting; });

    if (fileLimitHint) {
        fileLimitHint.textContent = selectedMode === "jpg-to-pdf"
            ? "Chọn 1 hoặc nhiều ảnh JPG/PNG (tối đa 30 ảnh, tổng 20 MB)"
            : "Chọn 1 tệp, dung lượng tối đa 20 MB";
    }

    if (selectedMode === "pdf-to-word") {
        convertHelp.textContent = "PDF có văn bản, tối đa 20 MB và 100 trang. Chưa hỗ trợ PDF scan.";
    } else if (selectedMode === "word-to-pdf") {
        convertHelp.textContent = "Chọn file Word .docx, tối đa 20 MB. Máy chủ cần cài LibreOffice.";
    } else if (selectedMode === "pdf-to-jpg") {
        convertHelp.textContent = "Chọn file PDF, tối đa 20 MB và 100 trang. 1 trang tải ảnh JPG, từ 2 trang trở lên đóng gói file ZIP.";
    } else if (selectedMode === "jpg-to-pdf") {
        convertHelp.textContent = "Chọn 1 hoặc nhiều ảnh JPG/JPEG/PNG, xếp theo thứ tự chọn và gộp thành 1 file PDF.";
    } else {
        convertHelp.textContent = "Công cụ này sẽ được xây dựng ở giai đoạn tiếp theo.";
    }
}

// Nhận tệp từ hộp thoại hoặc kéo thả; kiểm tra trước khi gửi lên server.
function checkFiles(fileList) {
    if (isConverting) return;

    const files = Array.from(fileList || []);
    if (files.length === 0) {
        selectedFiles = [];
        fileStatus.textContent = "Bạn chưa chọn tệp.";
        updateConvertButton();
        return;
    }

    const extensionList = fileInput.accept.toLowerCase().split(",").map(function (x) { return x.trim(); });

    // Chế độ JPG/PNG -> PDF: cho phép chọn/kéo thả nhiều ảnh và nối thêm theo thứ tự chọn.
    if (selectedMode === "jpg-to-pdf") {
        const nextFiles = selectedFiles.slice();
        let totalSize = nextFiles.reduce(function (sum, item) { return sum + item.size; }, 0);

        for (let i = 0; i < files.length; i++) {
            const file = files[i];
            const name = file.name.toLowerCase();
            if (!extensionList.some(function (ext) { return name.endsWith(ext); })) {
                fileStatus.textContent = "Sai định dạng (" + file.name + "). Chỉ nhận ảnh JPG, JPEG hoặc PNG.";
                updateConvertButton();
                return;
            }
            if (file.size === 0) {
                fileStatus.textContent = "Ảnh '" + file.name + "' đang trống.";
                updateConvertButton();
                return;
            }
            // Bỏ qua nếu người dùng chọn trùng đúng ảnh vừa thêm trước đó.
            const alreadyAdded = nextFiles.some(function (f) {
                return f.name === file.name && f.size === file.size && f.lastModified === file.lastModified;
            });
            if (alreadyAdded) continue;

            if (nextFiles.length + 1 > MAX_IMAGE_COUNT) {
                fileStatus.textContent = "Chỉ được gộp tối đa " + MAX_IMAGE_COUNT + " ảnh mỗi lần.";
                updateConvertButton();
                return;
            }
            if (totalSize + file.size > MAX_TOTAL_SIZE) {
                fileStatus.textContent = "Tổng dung lượng các ảnh vượt quá 20 MB.";
                updateConvertButton();
                return;
            }
            nextFiles.push(file);
            totalSize += file.size;
        }

        selectedFiles = nextFiles;
        const orderedNames = selectedFiles.map(function (f, idx) {
            return (idx + 1) + ". " + f.name;
        }).join(", ");
        fileStatus.textContent = "Đã chọn " + selectedFiles.length + " ảnh (" + formatSizeMB(totalSize) + "): " + orderedNames + ". Có thể chọn thêm ảnh hoặc nhấn Chuyển đổi sang PDF.";
        updateConvertButton();
        return;
    }

    // Các chế độ còn lại: chỉ nhận 1 tệp mỗi lần.
    selectedFiles = [];
    if (files.length !== 1) {
        fileStatus.textContent = "Chỉ được chọn một tệp mỗi lần.";
        updateConvertButton();
        return;
    }

    const file = files[0];
    const name = file.name.toLowerCase();
    if (!extensionList.some(function (ext) { return name.endsWith(ext); })) {
        fileStatus.textContent = "Sai định dạng. Vui lòng chọn đúng loại tệp.";
    } else if (file.size === 0) {
        fileStatus.textContent = "Tệp đang trống.";
    } else if (file.size > MAX_TOTAL_SIZE) {
        fileStatus.textContent = "Tệp vượt quá 20 MB.";
    } else if (!SUPPORTED_MODES.includes(selectedMode)) {
        fileStatus.textContent = "Công cụ này chưa được hỗ trợ.";
    } else {
        selectedFiles = [file];
        const targetName = getTargetLabel(selectedMode);
        fileStatus.textContent = "Đã chọn: " + file.name + ". Nhấn Chuyển đổi sang " + targetName + ".";
    }
    updateConvertButton();
}

chooseButton.addEventListener("click", function (event) {
    event.stopPropagation();
    fileInput.value = "";
    fileInput.click();
});

dropzone.addEventListener("click", function (event) {
    if (isConverting) return;
    if (event.target !== chooseButton && event.target !== fileInput) {
        fileInput.value = "";
        fileInput.click();
    }
});

dropzone.addEventListener("keydown", function (event) {
    if (!isConverting && event.target === dropzone && (event.key === "Enter" || event.key === " ")) {
        event.preventDefault();
        fileInput.value = "";
        fileInput.click();
    }
});

fileInput.addEventListener("change", function () {
    checkFiles(fileInput.files);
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
    checkFiles(event.dataTransfer.files);
});

// Khi đổi công cụ, bỏ file cũ để tránh gửi sai định dạng.
toolCards.forEach(function (card) {
    card.addEventListener("click", function () {
        if (isConverting) return;
        toolCards.forEach(function (item) { item.classList.remove("active"); });
        card.classList.add("active");
        selectedMode = card.dataset.mode;
        selectedFiles = [];
        fileInput.value = "";
        fileInput.accept = card.dataset.accept;
        fileInput.multiple = selectedMode === "jpg-to-pdf";
        document.getElementById("pageTitle").textContent = card.dataset.title;
        fileStatus.textContent = SUPPORTED_MODES.includes(selectedMode)
            ? "" : "Công cụ này đang được phát triển.";
        updateConvertButton();
        document.getElementById("tai-tep").scrollIntoView({ behavior: "smooth" });
    });
});

// Xác định tên tệp tải về dựa trên chế độ và Content-Type từ server.
function getDownloadFilename(mode, files, contentType) {
    const baseName = files[0].name.replace(/\.[^.]+$/, "");
    if (mode === "word-to-pdf") return baseName + ".pdf";
    if (mode === "jpg-to-pdf") {
        return files.length > 1 ? baseName + "_gop.pdf" : baseName + ".pdf";
    }
    if (mode === "pdf-to-jpg") {
        return contentType.includes("application/zip") ? baseName + "_jpg.zip" : baseName + ".jpg";
    }
    return baseName + ".docx";
}

// Gửi tệp lên Flask, tải về kết quả tương ứng.
convertButton.addEventListener("click", async function () {
    if (isConverting || selectedFiles.length === 0 || !SUPPORTED_MODES.includes(selectedMode)) return;

    const filesToSend = selectedFiles.slice();
    isConverting = true;
    updateConvertButton();
    fileStatus.textContent = "Đang chuyển đổi, vui lòng đợi...";

    const data = new FormData();
    data.append("mode", selectedMode);
    if (selectedMode === "jpg-to-pdf") {
        filesToSend.forEach(function (imgFile) {
            data.append("files", imgFile);
        });
    } else {
        data.append("file", filesToSend[0]);
    }

    try {
        const response = await fetch("/api/convert", { method: "POST", body: data });
        if (!response.ok) {
            const errorData = await response.json().catch(function () { return {}; });
            throw new Error(errorData.error || "Không thể chuyển đổi tệp.");
        }

        const contentType = (response.headers.get("Content-Type") || "").toLowerCase();
        const resultBlob = await response.blob();
        const url = URL.createObjectURL(resultBlob);
        const link = document.createElement("a");
        link.href = url;
        link.download = getDownloadFilename(selectedMode, filesToSend, contentType);
        document.body.appendChild(link);
        link.click();
        link.remove();
        // Giải phóng bộ nhớ sau khi trình duyệt bắt đầu tải.
        window.setTimeout(function () { URL.revokeObjectURL(url); }, 3000);

        if (selectedMode === "pdf-to-jpg" && contentType.includes("application/zip")) {
            fileStatus.textContent = "Thành công! File ZIP chứa các ảnh JPG đã được tải về.";
        } else if (selectedMode === "jpg-to-pdf") {
            fileStatus.textContent = filesToSend.length > 1
                ? "Thành công! Đã gộp " + filesToSend.length + " ảnh thành file PDF và tải về."
                : "Thành công! File PDF đã được tải về.";
            // Làm mới danh sách ảnh sau khi gộp xong để lần chọn sau bắt đầu mới.
            selectedFiles = [];
        } else {
            fileStatus.textContent = "Thành công! File " + getTargetLabel(selectedMode) + " đã được tải về.";
        }
    } catch (error) {
        fileStatus.textContent = "Lỗi: " + error.message;
    } finally {
        isConverting = false;
        updateConvertButton();
    }
});

/* Thay đổi hình minh họa theo công cụ được chọn */

function capNhatHinhMinhHoa(loai) {
    const hinhTrai = document.querySelector(".picture-pdf");
    const hinhPhai = document.querySelector(".picture-word");
    const muiTen = document.querySelector(".picture-arrow");

    const hinhAnh = {
        "PDF sang Word": ["PDF", "DOC", "#f4433e", "#2e7be6"],
        "Word sang PDF": ["DOC", "PDF", "#2e7be6", "#f4433e"],
        "PDF sang JPG": ["PDF", "JPG", "#f4433e", "#c62caf"],
        "JPG sang PDF": ["JPG", "PDF", "#c62caf", "#f4433e"]
    };

    const hinh = hinhAnh[loai];

    if (!hinh || !hinhTrai || !hinhPhai) return;

    hinhTrai.textContent = hinh[0];
    hinhPhai.textContent = hinh[1];

    hinhTrai.style.color = hinh[2];
    hinhPhai.style.color = hinh[3];

    if (muiTen) muiTen.textContent = "→";
}

// Khi chọn công cụ khác, hình minh họa cũng thay đổi
document.querySelectorAll(".tool-card").forEach(function(card) {
    card.addEventListener("click", function() {
        capNhatHinhMinhHoa(card.dataset.label);
    });
});

// Hiển thị hình đúng với công cụ đang được chọn
const congCuHienTai = document.querySelector(".tool-card.active");

if (congCuHienTai) {
    capNhatHinhMinhHoa(congCuHienTai.dataset.label);
}


updateConvertButton();