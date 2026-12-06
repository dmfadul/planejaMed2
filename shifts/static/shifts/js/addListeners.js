function getCSRFToken() {
    return document.querySelector('[name=csrfmiddlewaretoken]')?.value;
}

function formatApiErrors(data) {
    if (data.detail) {
        return data.detail;
    }

    return Object.entries(data)
        .map(([field, messages]) => {
            if (Array.isArray(messages)) {
                return `${messages.join(", ")}`;
            }

            return `${messages}`;
        })
        .join("<br>");
}

document.getElementById('balance-confirm-button').addEventListener('click', async () => {
    if (!selectedBalanceCell) return;

    const payload = {
        action: selectedBalanceCell.dataset.action,
        cardCRM: selectedBalanceCell.dataset.cardcrm,
        shift: selectedBalanceCell.dataset.shift,
        center: selectedBalanceCell.dataset.center,
        day: selectedBalanceCell.dataset.day,
        month: selectedBalanceCell.dataset.monthNumber,
        startHour: selectedBalanceCell.dataset.startHour,
        endHour: selectedBalanceCell.dataset.endHour,
    };

    const response = await fetch('/api/user-requests/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCSRFToken(),
        },
        body: JSON.stringify(payload),
    });

    const data = await response.json();

    if (!response.ok) {
        const errorBox = document.getElementById('balance-modal-errors');
        
        errorBox.innerHTML = formatApiErrors(data);
        errorBox.classList.remove('d-none');
        
        return;
    }
    
    const modalElement = document.getElementById('balanceConfirmModal');
    const modal = bootstrap.Modal.getInstance(modalElement);
    modal.hide();
    console.log("✅ Balance request sent successfully:", data);
    showPageMessage("Pedido de inclusão enviado com sucesso!", "success");

    selectedBalanceCell.classList.add("balance-confirmed");
    selectedBalanceCell = null;
});


function addListeners() {
    const cells = document.querySelectorAll('.cell-col');
    const balanceCells = document.querySelectorAll('.balance-cell');
    const names = document.querySelectorAll('.name-col');
    const h_days = document.querySelectorAll('.header');
    const addButton = document.getElementById('edit-add-button');
    const remButton = document.getElementById('edit-rem-button');
    const sumButton = document.getElementById('sum-hours-button');
    const backButton = document.getElementById('back-button');
    const printButton = document.getElementById('print-button');
    const reportButton = document.getElementById('report-button');

    const template = tableData.template;

    console.log("✅ addListeners running after table render.");

    addTablePickers();

    if (reportButton) {
        console.log("✅ Report button found, adding click listener.");
        reportButton.addEventListener("click", function() {
            const center = tableData.center;
            const month = tableData.month_number;
            const year = tableData.year;

            let reportUrl = `/shifts/report/${center}/`;

            if (month && year) {
                reportUrl += `${month}/${year}/`;
            } else {
                reportUrl += "0/0/";
            }
        
            window.open(reportUrl, '_blank');
        });
    }

    if (printButton) {
        printButton.addEventListener("click", function() {
            const center = tableData.center;
            const month = tableData.month_number;
            const year = tableData.year;
            console.log("Print button clicked. Center:", center, "Month:", month, "Year:", year);
            let printUrl = `/shifts/printable/${center}/`;

            if (month && year) {
                printUrl += `${month}/${year}/`;
            } else {
                printUrl += "0/0/";
            }
        
            window.open(printUrl, '_blank');
        });
    }

    cells.forEach(cell => {
        cell.addEventListener('click', () => {
            clickCell(cell);
        });
    });

    balanceCells.forEach(cell => {
        cell.addEventListener('click', () => {
            clickBalanceCell(cell);
        });
    });

    names.forEach(name => {
        name.addEventListener('click', () => {
            clickName(name, template);
        });
    });
    
    if (h_days.length > 0) {
        h_days.forEach(header => {
            header.addEventListener('click', () => {
                clickHeader(header);
            });
        });
    }

    if (addButton) {
        addButton.addEventListener('click', () => executeEdit('add'));
    }

    if (remButton) {
        remButton.addEventListener('click', () => executeEdit('remove'));
    }

    if (backButton) {
        backButton.addEventListener('click', () => {
            if (tableData.template == "sum_days_base") {
                window.location.href = `/shifts/basetable/${tableData.center}/`;
            } else if (tableData.template == "sum_days_month") {
                window.location.href = `/shifts/monthtable/${tableData.center}/${tableData.month_number}/${tableData.year}/`;
            } else if (tableData.template == "doctor_basetable") {
                window.location.href = `/shifts/basetable/${tableData.center}/`;
            } else {
                console.error("Unknown template type:", tableData.template);
            }
        });
    }

    if (sumButton) {
        sumButton.addEventListener('click', () => {
            if (tableData.template == "basetable") {
                window.location.href = `/shifts/sum-days/${tableData.center}/`;
            }else if (tableData.template == "month_table") {
                window.location.href = `/shifts/sum-days/${tableData.center}/${tableData.month_number}/${tableData.year}/`;
            }else{
                console.error("Unknown template type:", tableData.template);
            }
        })
    }
}


// Center / doctor / month pickers in the control panel: jump straight to another table.
function addTablePickers() {
    const centerPicker = document.getElementById('center-picker');
    const doctorPicker = document.getElementById('doctor-picker');
    const monthPicker = document.getElementById('month-picker');

    if (!centerPicker && !doctorPicker && !monthPicker) return;

    const goToSelectedTable = () => {
        const center = centerPicker ? centerPicker.value : tableData.center;
        const crm = encodeURIComponent(doctorPicker ? doctorPicker.value : tableData.doctor_crm);

        let url = `/shifts/basetable/${center}/`;
        if (tableData.template === "doctortable_base") {
            url = `/shifts/doctortable/${crm}/`;
        } else if (tableData.template === "doctortable_month") {
            const [month, year] = monthPicker.value.split('/');
            url = `/shifts/doctortable/${crm}/${month}/${year}/`;
        } else if (monthPicker) {
            const [month, year] = monthPicker.value.split('/');
            url = `/shifts/monthtable/${center}/${month}/${year}/`;
        }

        // Selections from this table make no sense on another one: leave edit mode.
        if (typeof clearState === 'function') clearState();

        document.querySelector('.table-control-panel')?.classList.add('tcp-loading');
        window.location.href = url;
    };

    [centerPicker, doctorPicker, monthPicker].forEach(picker => {
        if (picker) picker.addEventListener('change', goToSelectedTable);
    });

    // Browsers restore the last chosen option on "back"; resync with this page.
    window.addEventListener('pageshow', () => {
        if (centerPicker) centerPicker.value = tableData.center;
        if (doctorPicker) doctorPicker.value = tableData.doctor_crm;
        if (monthPicker && tableData.month_number) {
            monthPicker.value = `${tableData.month_number}/${tableData.year}`;
        }
        document.querySelector('.table-control-panel')?.classList.remove('tcp-loading');
    });
}
