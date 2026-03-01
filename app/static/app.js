let table = null;
let dataset = {
    fileName: "",
    columns: [],
    rows: [],
};

const fileInput = document.getElementById("file-input");
const uploadButton = document.getElementById("upload-btn");
const addRowButton = document.getElementById("add-row-btn");
const exportButton = document.getElementById("export-btn");
const exportNameInput = document.getElementById("export-name");
const datasetPanel = document.getElementById("dataset-panel");
const statusNode = document.getElementById("status");
const fileNameNode = document.getElementById("file-name");
const rowCountNode = document.getElementById("row-count");
const columnCountNode = document.getElementById("column-count");

uploadButton.addEventListener("click", () => {
    uploadParquet().catch((error) => {
        setStatus(error.message, "error");
    });
});

addRowButton.addEventListener("click", () => {
    if (!table || dataset.columns.length === 0) {
        return;
    }

    const row = {
        __row_id: createRowId(),
    };

    dataset.columns.forEach((column) => {
        row[column.name] = blankValue(column.kind);
    });

    table.addRow(row, true);
    refreshStats();
    setStatus("已新增空行。", "success");
});

exportButton.addEventListener("click", () => {
    exportParquet().catch((error) => {
        setStatus(error.message, "error");
    });
});

function setStatus(message, type = "") {
    statusNode.textContent = message;
    statusNode.className = `status ${type}`.trim();
}

function blankValue(kind) {
    if (kind === "boolean") {
        return false;
    }
    return "";
}

function createRowId() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
        return window.crypto.randomUUID();
    }
    return `row_${Date.now()}_${Math.random().toString(16).slice(2)}`;
}

function guessExportName(fileName) {
    if (!fileName) {
        return "edited.parquet";
    }
    const dotIndex = fileName.lastIndexOf(".");
    const base = dotIndex > 0 ? fileName.slice(0, dotIndex) : fileName;
    return `${base}_edited.parquet`;
}

function displayValue(value) {
    if (value === null || value === undefined) {
        return "";
    }

    if (typeof value === "object") {
        return JSON.stringify(value);
    }

    return value;
}

function formatCell(cell) {
    const value = cell.getValue();
    if (value === null || value === undefined || value === "") {
        return "";
    }
    return String(value);
}

function buildColumns(columns) {
    const actionColumn = {
        title: "",
        field: "__actions",
        hozAlign: "center",
        headerSort: false,
        width: 68,
        frozen: true,
        formatter() {
            return '<button class="row-delete" type="button" title="删除此行">×</button>';
        },
        cellClick(_event, cell) {
            cell.getRow().delete();
            refreshStats();
            setStatus("已删除当前行。", "success");
        },
    };

    return [
        actionColumn,
        ...columns.map((column) => ({
            title: column.name,
            field: column.name,
            editor: column.kind === "boolean" ? "tickCross" : (column.kind === "json" ? "textarea" : "input"),
            sorter: "string",
            formatter: formatCell,
            headerFilter: "input",
        })),
    ];
}

function normalizeRows(rows, columns) {
    return rows.map((row) => {
        const copy = { ...row };
        columns.forEach((column) => {
            copy[column.name] = displayValue(copy[column.name]);
        });
        return copy;
    });
}

function renderTable() {
    const tableElement = document.getElementById("table");
    const data = normalizeRows(dataset.rows, dataset.columns);

    if (table) {
        table.destroy();
    }

    table = new Tabulator(tableElement, {
        data,
        columns: buildColumns(dataset.columns),
        layout: "fitDataStretch",
        responsiveLayout: "collapse",
        height: "70vh",
        movableColumns: true,
        history: true,
        clipboard: true,
        pagination: data.length > 200 ? "local" : false,
        paginationSize: 50,
        placeholder: "当前没有数据。",
    });
}

function refreshStats() {
    const rowCount = table ? table.getData().length : dataset.rows.length;
    rowCountNode.textContent = String(rowCount);
    columnCountNode.textContent = String(dataset.columns.length);
    fileNameNode.textContent = dataset.fileName || "-";
}

async function uploadParquet() {
    const file = fileInput.files[0];
    if (!file) {
        throw new Error("请先选择 parquet 文件。");
    }

    uploadButton.disabled = true;
    setStatus("正在读取 parquet 文件...", "");

    const formData = new FormData();
    formData.append("file", file);

    try {
        const response = await fetch("/api/upload", {
            method: "POST",
            body: formData,
        });

        const payload = await response.json();

        if (!response.ok) {
            throw new Error(payload.detail || "读取失败。");
        }

        dataset = payload;
        exportNameInput.value = guessExportName(payload.fileName);
        renderTable();
        datasetPanel.classList.remove("hidden");
        addRowButton.disabled = false;
        exportButton.disabled = false;
        refreshStats();
        setStatus(`已加载 ${payload.rowCount} 行数据，可以直接编辑并导出。`, "success");
    } finally {
        uploadButton.disabled = false;
    }
}

async function exportParquet() {
    if (!table) {
        throw new Error("当前没有可导出的数据。");
    }

    exportButton.disabled = true;
    setStatus("正在导出 parquet 文件...", "");

    const body = {
        file_name: exportNameInput.value || "edited.parquet",
        columns: dataset.columns,
        rows: table.getData().map((row) => {
            const cleaned = {};
            dataset.columns.forEach((column) => {
                cleaned[column.name] = row[column.name];
            });
            return cleaned;
        }),
    };

    try {
        const response = await fetch("/api/export", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify(body),
        });

        if (!response.ok) {
            const payload = await response.json();
            throw new Error(payload.detail || "导出失败。");
        }

        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = exportNameInput.value || "edited.parquet";
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        URL.revokeObjectURL(url);

        setStatus("导出完成，浏览器已开始下载新文件。", "success");
    } finally {
        exportButton.disabled = false;
    }
}
