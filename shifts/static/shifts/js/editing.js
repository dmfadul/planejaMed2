// Initialize state from localStorage or use default state if not present
let state = JSON.parse(localStorage.getItem('tableState')) || {
    editing: false,
    tableType: null, // 'BASE', 'MONTH' or null
    action: null, // 'add', 'remove' or null
    center: null,
    month: null,
    year: null,
    status: null, // 'BASE, 'ORIGINAL' or 'REALIZED'
    selectedCells: [],
};

// Save state to localStorage whenever it changes
function saveState() {
    localStorage.setItem('tableState', JSON.stringify(state));
}

function clearState() {
    localStorage.removeItem('tableState');
    state = {
        editing: false,
        tableType: null,
        action: null,
        center: null,
        month: null,
        year: null,
        selectedCells: [],
    };
}

function toggleEditing() {
    state.editing = !state.editing;
    state.tableType = tableData["table_type"];
    
    const editButton = document.getElementById('edit-button');
    const defaultButtons = document.getElementById('default-buttons');
    const editButtons = document.getElementById('edit-buttons');

    if (state.editing) {
        editButton.textContent = "Fechar";
        editButton.classList.add("editing-active");
        defaultButtons.style.display = "none";
        editButtons.style.display = "flex"; // flex or block, depending on layout
    } else {
        editButton.textContent = "Editar";
        editButton.classList.remove("editing-active");
        defaultButtons.style.display = "flex";
        editButtons.style.display = "none";

        state.action = null; // Reset action when editing is finished
        clearSelectedCells();
        clearState(); // Clear state when editing is finished
    }

    saveState(); // Save state to localStorage
}

// Restore UI state when the page loads
function restoreUI() {
    const editButton = document.getElementById('edit-button');
    const defaultButtons = document.getElementById('default-buttons');
    const editButtons = document.getElementById('edit-buttons');

    if (editButton && defaultButtons && editButtons) {
        if (state.editing) {
            editButton.textContent = "Fechar";
            editButton.classList.add("editing-active");
            defaultButtons.style.display = "none";
            editButtons.style.display = "flex";
        } else {
            editButton.textContent = "Editar";
            editButton.classList.remove("editing-active");
            defaultButtons.style.display = "flex";
            editButtons.style.display = "none";
        }

        // Restore selected cells' visual state
        state.selectedCells.forEach(cellData => {
            const cell = document.getElementById(cellData.cellID);
            if (cell) {
                cell.classList.add("selected");
                cell.style.backgroundColor = "gray";
            }
        });
    }
}

let selectedBalanceCell = null;
function clickBalanceCell(cell) {
    selectedBalanceCell = cell;

    const value = parseInt(cell.dataset.value, 10);
    if (isNaN(value) || value >= 0) {
        return; // Ignore clicks on cells without a value or with non-negative balance
    }

    if (value % 6 !== 0) {
        alert("Valor de saldo inválido. O valor deve ser um múltiplo de 6.");
        return;
    }

    document.getElementById('balance-modal-center').textContent = cell.dataset.center;
    document.getElementById('balance-modal-day').textContent = cell.dataset.day;
    document.getElementById('balance-modal-month').textContent = cell.dataset.month;
    document.getElementById('balance-modal-start-hour').textContent = cell.dataset.startHour;
    document.getElementById('balance-modal-end-hour').textContent = cell.dataset.endHour;


    const modal = new bootstrap.Modal(document.getElementById('balanceConfirmModal'));
    
    const errorBox = document.getElementById('balance-modal-errors');
    errorBox.innerHTML = "";
    errorBox.classList.add('d-none');

    modal.show();
}

function clickCell(cell) {
    if (!state.editing) return;

    let currentlySelected = cell.classList.contains("selected");
    if (currentlySelected) {
        cell.classList.remove("selected");
        cell.style.backgroundColor = ""; // Reset background color
        // Remove cell from selectedCells
        state.selectedCells = state.selectedCells.filter(c => c.cellID !== cell.id);
    } else {
        cell.classList.add("selected");
        cell.style.backgroundColor = "gray"; // Highlight selected cell
        getCellData(cell); // Add cell data to state.selectedCells
    }

    saveState(); // Save state to localStorage
}

function clickName(name, template) {
    saveState(); // Save state before navigating

    // TODO: Add rules for different templates if needed
    if(template === "basetable") {
        window.location.href = `/shifts/basetable/${tableData.center}/${name.id}/`;
    } else if (template === "doctortable_base") {
        // Row ids are center abbreviations: open that center's full table.
        clearState();
        window.location.href = `/shifts/basetable/${name.id}/`;
    } else if (template === "doctortable_month") {
        clearState();
        window.location.href = `/shifts/monthtable/${name.id}/${tableData.month_number}/${tableData.year}/`;
    }
}

async function clickHeader(header) {
    const columnIndex = Array.from(header.parentElement.children).indexOf(header);
    const table = header.closest("table");

    if (!table) return;
    if (tableData.table_type === "BASE") return;
    // if (!state.editing) return; // uncomment this line after testing
    if (["SAB", "DOM"].includes(header.textContent.trim())) return; // Ignore weekend headers
    
    const data = {
        center: tableData.center,
        monthNumber: tableData.month_number,
        year: tableData.year,
        day: header.id.split('-')[1],
    };
    try {
        const response = await fetch('/shifts/update-holiday', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken'),
            },
            body: JSON.stringify(data),
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || `Server responded with status ${response.status}`);
        }
        console.log("Holiday status updated successfully!");
    } catch (error) {
        console.error('Error:', error);
        alert(error.message);  // 🟥 Shows backend error message here
        return; // Exit if there's an error
    }
    
    hasHoliday = false;
    if (header.classList.contains("holiday")) {
        hasHoliday = true;
    }

    const rows= table.rows;

    for (let i = 0; i < rows.length; i++) {
        const cell = rows[i].cells[columnIndex];
        if (!cell) continue;

        if (hasHoliday) {
            cell.classList.remove('holiday');
        } else {
            cell.classList.add('holiday');
        }
    }
}

function clearSelectedCells() {
    document.querySelectorAll('.selected').forEach(cell => {
        cell.classList.remove('selected');
        cell.style.backgroundColor = ""; // Reset background color
    });
    state.selectedCells = []; // Clear selected cells in state
    saveState(); // Save state to localStorage
}

function executeEdit(action) {
    if (!state.editing) return;
    
    state.action = action;
    getData();
    
    if (state.selectedCells.length === 0) return;
    
    if (action === "add") {
        openModalAdd(state.selectedCells);
    } else if (action === "remove") {
        sendData();
    } else {
        console.log("an error occurred, invalid action");
    }

    saveState(); // Save state to localStorage
}

function getData() {
    state.selectedCells = []; // Clear selected cells

    document.querySelectorAll('.selected').forEach(cell => {
        getCellData(cell);
    });

    // Get table data
    state.center = tableData["center"];
    state.month = tableData["month"];
    state.year = tableData["year"];
    state.status = tableData["status"];
    // Doctor tables (rows = centers): the doctor is fixed, the center comes from each cell.
    state.doctorCRM = tableData["doctor_crm"] || null;
    
    saveState(); // Save state to localStorage
}

function getCellData(cell) {
    // Collect data from the cell
    let doctorCRM = cell.closest("tr").querySelector("td").getAttribute("id");
    let doctorName = cell.closest("tr").querySelector("td").textContent.trim();
    let weekDay = cell.closest("table").querySelectorAll("tr")[0].cells[cell.cellIndex].textContent;
    let monthDay = cell.closest("table").querySelectorAll("tr")[1].cells[cell.cellIndex].textContent;

    // Add cell data to state.selectedCells
    state.selectedCells.push({
        weekDay: weekDay,
        monthDay: monthDay,
        doctorCRM: doctorCRM,
        doctorName: doctorName,
        hourValue: cell.textContent,
        cellID: cell.id,
    });
}

// Run restoreUI when the page loads
document.addEventListener('DOMContentLoaded', restoreUI);