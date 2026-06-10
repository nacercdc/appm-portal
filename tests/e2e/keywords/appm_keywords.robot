*** Settings ***
Documentation     Reusable APPM-specific keywords for Robot Framework UI tests.
Library           SeleniumLibrary
Library           Collections

*** Variables ***
${BASE_URL}       ${ADMIN_URL}
${PORTAL_URL}     ${PORTAL_BASE_URL}
${BROWSER}        headlesschrome
${IMPLICIT_WAIT}  5s
${TIMEOUT}        15s

*** Keywords ***

# ── Browser lifecycle ───────────────────────────────────────────
Open APPM Browser
    [Documentation]    Opens a headless Chrome session.
    Open Browser    ${BASE_URL}    ${BROWSER}
    Set Selenium Implicit Wait    ${IMPLICIT_WAIT}
    Set Selenium Timeout          ${TIMEOUT}
    Maximize Browser Window

Close APPM Browser
    Close All Browsers

# ── Authentication ──────────────────────────────────────────────
Log In As APPM User
    [Arguments]    ${username}    ${password}
    Go To          ${BASE_URL}/login/
    Wait Until Element Is Visible    id:id_username
    Input Text     id:id_username    ${username}
    Input Text     id:id_password    ${password}
    Click Button   xpath://input[@type='submit']
    Wait Until Page Contains    Site administration

Log In As MS User
    [Arguments]    ${username}    ${password}
    Go To          ${PORTAL_URL}/login/
    Wait Until Element Is Visible    id:id_username
    Input Text     id:id_username    ${username}
    Input Text     id:id_password    ${password}
    Click Button   xpath://input[@type='submit']
    Wait Until Page Contains    APPM Member-State Portal

Log Out
    Go To    ${BASE_URL}/logout/

# ── Navigation ──────────────────────────────────────────────────
Go To Admin Module
    [Arguments]    ${app}    ${model}
    Go To    ${BASE_URL}/${app}/${model}/

Go To Portal Module
    [Arguments]    ${app}    ${model}
    Go To    ${PORTAL_URL}/${app}/${model}/

# ── Assertions ──────────────────────────────────────────────────
Page Should Show Success Message
    [Arguments]    ${text}
    Element Should Contain    css:.messagelist li.success    ${text}

Page Should Show Error Message
    [Arguments]    ${text}
    Element Should Contain    css:.messagelist li.error    ${text}

Table Should Contain Row
    [Arguments]    ${table_css}    ${text}
    Element Should Contain    css:${table_css}    ${text}

# ── Form helpers ─────────────────────────────────────────────────
Select From Django Select
    [Arguments]    ${field_id}    ${value}
    Select From List By Value    id:${field_id}    ${value}

Submit Django Form
    Click Button    xpath://input[@type='submit' and @value='Save']

Submit And Continue Editing
    Click Button    xpath://input[@name='_continue']
