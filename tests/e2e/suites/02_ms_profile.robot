*** Settings ***
Documentation     M01 MS Profile — FR-M01-001 to FR-M01-006
Resource          ../keywords/appm_keywords.robot
Resource          ../resources/test_data.robot
Suite Setup       Open APPM Browser
Suite Teardown    Close APPM Browser

*** Test Cases ***

APPM CS Can Create Member State
    [Tags]    m01    sprint1    functional
    Log In As APPM User    ${APPM_CS_USER}    ${APPM_CS_PASS}
    Go To Admin Module     members    memberstate
    Click Link    Add member state
    Input Text    id:id_name      Test Country Alpha
    Input Text    id:id_country   Alpha
    Select From Django Select    id_status    PENDING
    Submit Django Form
    Page Should Show Success Message    was added successfully

MS Admin Can View Own Profile Only
    [Tags]    m01    isolation    sprint1
    Log In As MS User    ${MS_ADMIN_USER}    ${MS_ADMIN_PASS}
    Go To Portal Module   members    memberstate
    # Should see exactly 1 row — own MS
    ${rows}=    Get Element Count    css:#result_list tbody tr
    Should Be Equal As Integers    ${rows}    1

MS Admin Cannot See Another MS Profile
    [Tags]    m01    isolation    sprint1    critical
    Log In As MS User    ${MS_ADMIN_USER}    ${MS_ADMIN_PASS}
    Go To Portal Module   members    memberstate
    Page Should Not Contain    Nigeria

MS Admin Can Update Contact Info
    [Tags]    m01    sprint1    functional
    Log In As MS User    ${MS_ADMIN_USER}    ${MS_ADMIN_PASS}
    Go To Portal Module   members    memberstate
    Click Link    css:#result_list tbody tr:first-child a
    Input Text    id:id_primary_contact_name    John Doe
    Submit And Continue Editing
    Page Should Show Success Message    was changed successfully
