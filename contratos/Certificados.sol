// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// @title Registro de certificados de cursos con huellas SHA-256.
/// @notice La direccion emisora se fija al desplegar. Cada codigo se registra una vez.
contract Certificados {
    struct Registro {
        bytes32 documento;
        address emisor;
        uint64 fecha;
    }

    address public immutable propietario;
    uint256 public immutable tarifa;
    mapping(bytes32 => Registro) public certificados;
    event CertificadoRegistrado(bytes32 indexed codigo, bytes32 documento,
        address indexed emisor, uint64 fecha, uint256 pago);
    event Retiro(address indexed destinatario, uint256 importe);

    constructor(uint256 tarifaWei) {
        propietario = msg.sender;
        tarifa = tarifaWei;
    }

    function registrar(bytes32 codigo, bytes32 documento) external payable {
        require(msg.sender == propietario, "Emisor no autorizado");
        require(codigo != bytes32(0) && documento != bytes32(0), "Huella vacia");
        require(certificados[codigo].fecha == 0, "Codigo ya registrado");
        require(msg.value == tarifa, "Pago incorrecto");
        uint64 fecha = uint64(block.timestamp);
        certificados[codigo] = Registro(documento, msg.sender, fecha);
        emit CertificadoRegistrado(codigo, documento, msg.sender, fecha, msg.value);
    }

    function verificar(bytes32 codigo, bytes32 documento) external view returns (bool) {
        Registro memory registro = certificados[codigo];
        return registro.fecha != 0 && registro.documento == documento;
    }

    function retirar() external {
        require(msg.sender == propietario, "Emisor no autorizado");
        uint256 importe = address(this).balance;
        require(importe > 0, "Saldo vacio");
        (bool enviado,) = payable(propietario).call{value: importe}("");
        require(enviado, "Transferencia fallida");
        emit Retiro(propietario, importe);
    }
}
