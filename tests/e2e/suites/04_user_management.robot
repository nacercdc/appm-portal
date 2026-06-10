*** Settings ***
Documentation     M13 User Administration — FR-M13-001 to FR-M13-004
Resource          ../keywords/appm_keywords.robot
Resource          ../resources/test_data.robot
Suite Setup       Open APPM Browser
Suite Teardown    Close APPM Browser

*** Test Cases ***

APPM Admin Can Create MS User Account
    [Tags]    m13    sprint1    functional    smoke
    Log In As APPM User    ${APPM_ADMIN_USER}    ${APPM_ADMIN_PASS}
    Go To Admin Module     members    user
    Click Link    Add user
    Input Text    id:id_username      new_ms_user_test
    Input Text    id:id_password1     TestPass123!New
    Input Text    id:id_password2     TestPass123!New
    Click Button  xpath://input[@value='Save and continue editing']
    Page Should Show Success Message    was added successfully

APPM Admin Can Send Invite Email
    [Tags]    m13    sprint1    functional
    Log In As APPM User    ${APPM_ADMIN_USER}    ${APPM_ADMIN_PASS}
    Go To Admin Module     members    user
    ${checkbox}=    Get WebElement    xpath://tr[td[contains(.,'new_ms_user_test')]]//input[@type='checkbox']
    Select Checkbox    ${checkbox}
    Select From List By Value    id:action-select    send_invite
    Click Button    xpath://button[@type='submit' and contains(.,'Go')]
    Page Should Contain    Invite sent

MS Admin Can View Own MS Users Only
    [Tags]    m13    isolation    sprint1    critical
    Log In As MS User    ${MS_ADMIN_USER}    ${MS_ADMIN_PASS}
    Go To Portal Module   members    user
    Page Should Not Contain    ms_proc_ng_test
    Page Should Not Contain    ms_fin_ng_test

MS Admin Cannot Add Users
    [Tags]    m13    sprint1    security
    Log In As MS User    ${MS_ADMIN_USER}    ${MS_ADMIN_PASS}
    Go To    ${PORTAL_URL}/members/user/add/
    # Should redirect to login or show permission denied
    Run Keyword And Continue On Failure    Page Should Not Contain    Add user

MS Admin Can Activate And Deactivate Own Users
    [Tags]    m13    sprint1    functional
    Log In As MS User    ${MS_ADMIN_USER}    ${MS_ADMIN_PASS}
    Go To Portal Module   members    user
    Click Link    ms_it_ke_test
    Unselect Checkbox     id:id_is_active
    Submit Django Form
    Page Should Show Success Message    was changed successfully
