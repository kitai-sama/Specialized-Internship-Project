

const fileInput = document.getElementById("fileInput");
const chooseButton = document.getElementById("chooseFile");
const dropzone = document.getElementById("dropzone");
const fileStatus = document.getElementById("fileStatus");
const toolCards = document.querySelectorAll(".tool-card");

// Menu ba gạch dành cho điện thoại và máy tính bảng.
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

// Mở cửa sổ chọn tệp.
chooseButton.addEventListener("click", function (event) {
    event.stopPropagation();
    fileInput.click();
});

dropzone.addEventListener("click", function (event) {
    if (event.target !== fileInput && event.target !== chooseButton) {
        fileInput.click();
    }
});

dropzone.addEventListener("keydown", function (event) {
    if (event.target === dropzone && (event.key === "Enter" || event.key === " ")) {
        event.preventDefault();
        fileInput.click();
    }
});

// Kiểm tra tệp mà người dùng chọn. xem xét loại tệp, kích thước và xem nó có trống hay không. 
// Nếu tệp hợp lệ, hiển thị tên tệp và thông báo rằng chức năng chuyển đổi đang được phát triển.
function checkFile(file) {
    if (!file) return;

    const extensions = fileInput.accept.split(",");
    const fileName = file.name.toLowerCase();
    const correctType = extensions.some(ext => fileName.endsWith(ext));

    if (!correctType) {
        fileStatus.textContent = "Sai định dạng tệp. Vui lòng chọn lại.";
    } else if (file.size > 20 * 1024 * 1024) {
        fileStatus.textContent = "Tệp vượt quá 20 MB.";
    } else if (file.size === 0) {
        fileStatus.textContent = "Tệp đang trống.";
    } else {
        fileStatus.textContent = "Đã chọn: " + file.name + ". Chức năng chuyển đổi đang được phát triển.";
    }
}

fileInput.addEventListener("change", function () {
    checkFile(fileInput.files[0]);
});

// Kéo và thả tệp.
dropzone.addEventListener("dragover", function (event) {
    event.preventDefault();
    dropzone.classList.add("drag-over");
});

dropzone.addEventListener("dragleave", function () {
    dropzone.classList.remove("drag-over");
});

dropzone.addEventListener("drop", function (event) {
    event.preventDefault();
    dropzone.classList.remove("drag-over");
    if (event.dataTransfer.files.length !== 1) {
        fileStatus.textContent = "Vui lòng chọn một tệp mỗi lần.";
        return;
    }
    checkFile(event.dataTransfer.files[0]);
});

// Chọn một công cụ trong danh sách. sẽ cập nhật tiêu đề trang, nhãn breadcrumb và loại tệp được chấp nhận.
toolCards.forEach(function (card) {
    card.addEventListener("click", function () {
        toolCards.forEach(item => item.classList.remove("active"));
        card.classList.add("active");

        document.getElementById("pageTitle").textContent = card.dataset.title;
        // Đã bỏ breadcrumb trong HTML nên không cần cập nhật breadcrumbMode.
        fileInput.accept = card.dataset.accept;
        fileInput.value = "";
        fileStatus.textContent = "";
        document.getElementById("tai-tep").scrollIntoView({ behavior: "smooth" });
    });
});
