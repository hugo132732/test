import regex as re
import pandas as pd
import parsers

formatted_text="""


                                                                                Informacion para Auditorias 


                                                                                               B91295212 EXTRAICE SL. 
        » 
             ed Santander                                                                    30 DE SETIEMBRE DE 2020 


                      " 
      DIO AINTOOO               0049 OE. SEVILLA, PZ PUERTA JEREZ. 1 6726 


                   CCEREQOO95039  CCELETTEROZ249014                              PZ  PUERTA DE JEREZ  1 
                     02 - 0060332041  EXTRAICE,S L                                 41004  SEVILLA 
                        Santander . N/A.  Bancos 
              Cliente: 
                       EXTRAICE SL. 


              CL EXTREMADURA 2 POL.IND.LOS LLANOS  BUZON 30 
              41909 SALTERAS 


                        Email:  adrian  xtraice.com 


        Empresa Auditora: 


                    CL-   0                      07014 -          -              - 


        Acompañamos  a  continuacion  la  informacion  financiera.  solicitada  por  Vas.  el  13  DE 
        NOVIEMBRE  DE  2020,  correspondiente  a  las  posiciones  que  el  cliente  indicado 
        mantenia en nuestra entidad a 30 DE SETIEMBRE DE 2020 


                            e 
                             Banco 
                               gw -—— 
                               - == -€ ce” — 


                                                     Banco Santander, SA  P* de Pereda 8-17 - Santander R M_de Santander. H  286, F  84,1  5”  de Soc  insc T*  CIF A-39000013 



                                                                                Informacion para Auditorias 


                                                                                            891295212 EXTRAICE SL 
            Sd Santander                                                                  30 DE SETIEMBRE DE 2020 


        Cuentas Corrientes y Depositos a plazo 


                                                                                                                TIPO              SALDO 


                Cuentas a  la  vista                                                                  INTERES          DIVISA           EUR 
                CUENTA CORRIENTE SANTANDER  —   0075  3080  240601008790  — EUR                              0,00 %                              0.00 
                SUPERCUENTA EMPRESAS           0049  6726  922016185678    USD                              0.00 %              24.87            21.27 
                CUENTA CORRIENTE SANTANDER  +   0075  0327  080801377528  —  EUR                              0.00%                          51 717.96 
                                                                                                  TOTAL                                51 739,23 


                                                               Banco Santander, SA.  P* de Pereda, 8-12  - Santander RM.  de Santander, H.  288, F. B4, 1 5%  de Soc. insc. Y*. CIF A-38000013 



                                                                               Informacion para Auditorias 


                                                                                           891295212 EXTRAICE SL 
            Sd Santander                                                                 30 DE SETIEMBRE DE 2020 


        Creditos, Prestamos, Avales y otras financiaciones 


                                                                              FECHA      TIPO                                 SALDO 


                 Cuentas  de  Credito                                       VENCTO    INTERES  —  LIMITE                 DIVISA               EUR 
                 CREDITO NEGOCIO A TIPO FIJO         0049  6726  912116193972    EUR  22-04-2023      145%        390 000.00                            2057117 
                 FINANCIACION COMERCIO EXTERIOR  — 0049  6726  922016191899    EUR  02.03-2019     29.00%              1.00                                0.00 
                                                                                                         TOTAL                                   2057117 
                     ,                                                              FECHA       TIPO                                    SALDO 
                 Prestamos                                                   VENCTO    INTERES   “  CONCEDIDO            DIVISA               EUR 
                 PRESTAMO ESTRUCTURADO A MEDIDA  0049  6726  92 1030615884  —  EUR  31-08-2021      149%        300 000.00                            56 696 33 
                 PRESTAMO TIPO FIJO TESORERIA BEI   0049  6728  93 1030816277    EUR  05-07-2073      150%        800 000 00                           34551178 
                 PRESTAMO PERSONAL TIPO VARIABLE  0049  6728  93 1030616678  —  EUR  28-07-2021      125%        500 000.00                           108 237 05 
                 (GENERICO) 
                 PRESTAMO PAGO DE IMPUESTOS      0049  6726  96 1030616797    EUR  1610-2020      175%          3 000.00                            4001.46 
                 PYMES 
                 PTMOS  PYMES ICO!F                0049  6726  9212306815225    EUR  30-04-2021      141%        100 000.00                            29 458 36 
                 ICO GARANTIA PYMES HASTA 1 5MM—    0049  6728  901230815252    EUR  03-04-2025      125%       1 200 000.00                         -4 200 000.00 
                 EUR 
                                                                                                         TOTAL                                -1 738.904.938 
                                                                                 PORC                      IMPORTE            RIESGO DE FIRMA 
                 Avales                                                       COMIS      LIMITE       EJECUTADO            DIVISA               EUR 
               |  AVAL TECNICO                      0049  6726  91 2110002915    EUR  030%  —  -2300,00             0.00                                -2 300.00 
                                    Destnatano  MARTINEZ MACIAS JUAN 
                                                                                                         TOTAL                                   -2.300,00 


                                                    Banco Santander.  SA  P" de Pereda, 3-12  -  Santander  R M_de Santander, H  786, F. 54, L  5%  de Soc  inse  1  CIF A-39000013 



                '                                                                                  Informacion  para Auditorias 


        ,                                                                                            B91295212 EXTRAICE SL. 
             Sd Santander                                                                       30 DE SETIEMBRE DE 2020 


        Informacion de intervinientes 


           Interviniente                                         Tipo de  Intervencion 
           ORTIZ DOMINGUEZ FRANCISCO                                      REPRE. LEGAL PERSONA JURIDICA 
           EXTRAICE SL.                                                    TITULAR 
           MINISTERIO DE ASUNTOS ECONOMICOS Y TRANSFORMACION DIGITAL        AVALISTA 
           MURILLO LOPEZ ANA                                               REPRE  LEGAL PERSONA JURIDICA 
           ORTIZ RIVERA ADRIAN                                             REPRE  LEGAL PERSONA JURIDICA 
           EXTRAICE SL                                                     BENEFICIARIO AVAL 
           PALOMO SOLIS FRANCISCO                                         DESTINATARIO AVAL 
           MARTINEZ MACIAS JUAN                                            DESTINATARIO AVAL 


                                                               Banco Santander, SA  P* de Pereda, 9-12  - Santander R M. de  Santander, H. 285, F. B4,  L. 5%  de Soc.  insc. 1*  CIF A-39000013 

"""

par = parsers.bsch.Parser(text = formatted_text, banco = "santander|bsch")
df, match_to_replace = par.parse_table()
