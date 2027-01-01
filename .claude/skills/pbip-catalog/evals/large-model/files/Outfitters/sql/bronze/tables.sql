create table bronze.crm_kna1 (
    kunnr text,
    name1 text,
    smtp_addr text,
    telf1 text,
    gbdat text,
    land1 text,
    ort01 text,
    pstlz text,
    kdgrp text,
    erdat text
);

create table bronze.crm_loyal (
    kunnr text,
    lvl text
);

create table bronze.erp_mara (
    matnr text,
    maktx text,
    matkl text,
    mvgr1 text,
    farbe text,
    groes text,
    ntgew text,
    stprs text,
    ersda text,
    lvorm text
);

create table bronze.erp_t023 (
    matkl text,
    wgbez text,
    abtnr text,
    spart text
);

create table bronze.erp_brand (
    mvgr1 text,
    bezei text,
    herkl text,
    eigen text
);

create table bronze.pos_t001w (
    werks text,
    name1 text,
    regio text,
    eroed text,
    verfl text,
    betrp text
);

create table bronze.pos_staff (
    werks text,
    ename text
);

create table bronze.pos_t005s (
    regio text,
    bezei text,
    land1 text,
    vkdir text
);

create table bronze.hr_pa0001 (
    pernr text,
    ename text,
    plans text,
    werks text,
    begda text,
    trfgr text,
    mstbr text
);

create table bronze.erp_lfa1 (
    lifnr text,
    name1 text,
    land1 text,
    zterm text,
    plifz text
);

create table bronze.erp_lfm1 (
    lifnr text,
    score text
);

create table bronze.mkt_cmp (
    cid text,
    ttl text,
    chn text,
    dt_from text,
    dt_to text,
    bdg text
);

create table bronze.mkt_chn (
    chn text,
    ttl text,
    grp text
);

create table bronze.fin_tcurt (
    waers text,
    ltext text,
    symb text
);

create table bronze.wms_t300 (
    lgnum text,
    lnumt text,
    regio text,
    kapaz text
);

create table bronze.pos_rsn (
    augru text,
    bezei text,
    defkt text
);

create table bronze.wms_carr (
    tdlnr text,
    name1 text,
    vsart text
);

create table bronze.pos_vbap (
    vbeln text,
    posnr text,
    kunnr text,
    matnr text,
    werks text,
    pernr text,
    cid text,
    waerk text,
    audat text,
    kwmeng text,
    netwr text,
    mwsbp text,
    kzwi3 text,
    wavwr text
);

create table bronze.pos_vbrp (
    vbeln text,
    aubel text,
    matnr text,
    werks text,
    augru text,
    fkdat text,
    fkimg text,
    netwr text,
    bonba text
);

create table bronze.wms_mard (
    matnr text,
    lgnum text,
    dlinl text,
    labst text,
    vmeng text,
    speme text
);

create table bronze.wms_mbew (
    matnr text,
    salk3 text
);

create table bronze.erp_ekpo (
    ebeln text,
    matnr text,
    lifnr text,
    lgnum text,
    bedat text,
    eindt text,
    menge text,
    wemng text,
    netwr text
);

create table bronze.wms_likp (
    vbeln text,
    vgbel text,
    tdlnr text,
    lgnum text,
    wadat text,
    podat text,
    netwr text,
    anzpk text
);

create table bronze.web_evt (
    sid text,
    uid text,
    chn text,
    cid text,
    ts text,
    pv text,
    dur text,
    cnv text
);
