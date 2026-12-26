package com.example.timetable.auth;

import com.example.timetable.common.BadRequestException;
import com.example.timetable.common.ConflictException;
import com.example.timetable.common.ResourceNotFoundException;
import com.example.timetable.user.User;
import com.example.timetable.user.UserRepository;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.UUID;

@Service
public class AuthService {

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;
    private final JwtService jwtService;

    public AuthService(
            UserRepository userRepository,
            PasswordEncoder passwordEncoder,
            JwtService jwtService
    ) {
        this.userRepository = userRepository;
        this.passwordEncoder = passwordEncoder;
        this.jwtService = jwtService;
    }

    @Transactional
    public AuthDtos.AuthResponse register(AuthDtos.RegisterRequest req) {
        String normalizedEmail = req.email().trim().toLowerCase();
        if (userRepository.existsByEmail(normalizedEmail)) {
            throw new ConflictException("Email đã được đăng ký: " + normalizedEmail);
        }

        User user = new User();
        user.setEmail(normalizedEmail);
        user.setPasswordHash(passwordEncoder.encode(req.password()));
        user.setFullName(req.fullName().trim());
        User saved = userRepository.save(user);

        String token = jwtService.generateToken(saved.getId().toString(), saved.getEmail());
        return new AuthDtos.AuthResponse(
                token,
                new AuthDtos.UserProfile(saved.getId(), saved.getEmail(), saved.getFullName())
        );
    }

    @Transactional(readOnly = true)
    public AuthDtos.AuthResponse login(AuthDtos.LoginRequest req) {
        String normalizedEmail = req.email().trim().toLowerCase();
        User user = userRepository.findByEmail(normalizedEmail)
                .orElseThrow(() -> new BadRequestException("Email hoặc mật khẩu không đúng."));

        if (!passwordEncoder.matches(req.password(), user.getPasswordHash())) {
            throw new BadRequestException("Email hoặc mật khẩu không đúng.");
        }

        String token = jwtService.generateToken(user.getId().toString(), user.getEmail());
        return new AuthDtos.AuthResponse(
                token,
                new AuthDtos.UserProfile(user.getId(), user.getEmail(), user.getFullName())
        );
    }

    @Transactional(readOnly = true)
    public AuthDtos.UserProfile getProfile(UUID userId) {
        User user = userRepository.findById(userId)
                .orElseThrow(() -> new ResourceNotFoundException("Không tìm thấy người dùng."));
        return new AuthDtos.UserProfile(user.getId(), user.getEmail(), user.getFullName());
    }
}
